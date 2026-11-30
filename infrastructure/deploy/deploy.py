"""One-command deployment of NIVARA to AWS (ap-south-1).

    py -m pip install boto3
    py infrastructure/deploy/deploy.py            # full deploy (backend + frontend + seed + smoke test)
    py infrastructure/deploy/deploy.py --check    # identity/region preflight only, creates nothing

Uses whatever AWS credentials boto3 finds (aws login / aws configure sso / env vars).
Never prints secrets. Generated secrets live in .deploy/ (gitignored).

Creates, in ap-south-1:
  * S3 bucket  nivara-artifacts-<account>-<region>   (private; Lambda package only)
  * CloudFormation stack nivara  (DynamoDB table, IAM role, Lambda, Function URL, log group, alarm)
  * Amplify Hosting app  nivara  (manual zip deployment of the built frontend)
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEPLOY_DIR = ROOT / ".deploy"
REGION = os.environ.get("AWS_REGION", "ap-south-1")
STACK = "nivara"
APP_NAME = "nivara"
BRANCH = "main"

sys.path.insert(0, str(ROOT / "backend"))


def log(msg: str) -> None:
    print(f"[deploy] {msg}", flush=True)


def session():
    import boto3

    return boto3.session.Session(region_name=REGION)


# ------------------------------------------------------------------ preflight

def preflight(s) -> str:
    from botocore.exceptions import NoCredentialsError

    try:
        ident = s.client("sts").get_caller_identity()
    except NoCredentialsError:
        sys.exit(
            "No AWS credentials found. In your own terminal run `aws login` (AWS CLI v2) or `aws configure sso`,\n"
            "choose region ap-south-1, then re-run this script. Never paste keys into chat or commit them."
        )
    arn = ident["Arn"]
    if arn.endswith(":root"):
        sys.exit("Refusing to deploy with root-user credentials. Sign in as an IAM / Identity Center user instead.")
    log(f"account ...{ident['Account'][-4:]}  principal {arn.split(':')[-1]}  region {REGION}")
    return ident["Account"]


# -------------------------------------------------------------------- secrets

def load_secrets() -> dict:
    from app.services.auth import hash_password

    DEPLOY_DIR.mkdir(exist_ok=True)
    (DEPLOY_DIR / ".gitignore").write_text("*\n", encoding="utf-8")
    path = DEPLOY_DIR / "secrets.json"
    data = json.loads(path.read_text()) if path.exists() else {}
    data.setdefault("tokenSecret", secrets.token_hex(32))
    if not data.get("responders"):
        password = secrets.token_urlsafe(14)
        data["responders"] = {"demo-responder": hash_password(password)}
        (DEPLOY_DIR / "responder-credentials.txt").write_text(f"username: demo-responder\npassword: {password}\n", encoding="utf-8")
        log("created responder 'demo-responder' (password saved to .deploy/responder-credentials.txt)")
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


# --------------------------------------------------------------------- amplify

def ensure_amplify_app(s) -> tuple[str, str]:
    amp = s.client("amplify")
    app = next((a for a in amp.list_apps(maxResults=50)["apps"] if a["name"] == APP_NAME), None)
    if app is None:
        app = amp.create_app(
            name=APP_NAME,
            description="NIVARA flood intelligence (Techfest Campus to Cloud)",
            platform="WEB",
            customHeaders=(
                "customHeaders:\n"
                "  - pattern: '**'\n"
                "    headers:\n"
                "      - key: Strict-Transport-Security\n        value: max-age=31536000; includeSubDomains\n"
                "      - key: X-Content-Type-Options\n        value: nosniff\n"
                "      - key: X-Frame-Options\n        value: DENY\n"
                "      - key: Referrer-Policy\n        value: strict-origin-when-cross-origin\n"
            ),
        )["app"]
        log(f"created Amplify app {app['appId']}")
    app_id = app["appId"]
    branches = amp.list_branches(appId=app_id)["branches"]
    if not any(b["branchName"] == BRANCH for b in branches):
        amp.create_branch(appId=app_id, branchName=BRANCH, stage="PRODUCTION")
    return app_id, f"https://{BRANCH}.{app['defaultDomain']}"


def deploy_frontend(s, app_id: str, api_url: str) -> None:
    fe = ROOT / "frontend"
    env = {**os.environ, "VITE_API_URL": api_url.rstrip("/")}
    npm = "npm.cmd" if os.name == "nt" else "npm"
    if not (fe / "node_modules").exists():
        log("installing frontend dependencies (fresh clone)")
        subprocess.run([npm, "ci"], cwd=fe, check=True)
    log("building frontend")
    subprocess.run([npm, "run", "build"], cwd=fe, env=env, check=True)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in (fe / "dist").rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(fe / "dist").as_posix())
    amp = s.client("amplify")
    dep = amp.create_deployment(appId=app_id, branchName=BRANCH)
    req = urllib.request.Request(dep["zipUploadUrl"], data=buf.getvalue(), method="PUT", headers={"Content-Type": "application/zip"})
    urllib.request.urlopen(req, timeout=120).read()
    amp.start_deployment(appId=app_id, branchName=BRANCH, jobId=dep["jobId"])
    for _ in range(60):
        status = amp.get_job(appId=app_id, branchName=BRANCH, jobId=dep["jobId"])["job"]["summary"]["status"]
        if status in ("SUCCEED", "FAILED", "CANCELLED"):
            break
        time.sleep(5)
    if status != "SUCCEED":
        sys.exit(f"Amplify deployment ended with status {status}")
    log("frontend deployed to Amplify Hosting")


# --------------------------------------------------------------------- backend

def build_lambda_zip() -> tuple[bytes, str]:
    buf = io.BytesIO()
    app_dir = ROOT / "backend" / "app"
    packs = ROOT / "data" / "citypack"
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(app_dir.rglob("*.py")):
            rel = f.relative_to(app_dir.parent).as_posix()
            if "__pycache__" in rel or rel.endswith("local_server.py"):
                continue
            z.write(f, rel)
        # every operational region's pack (loaded lazily, one region at a time) and the national registry
        for region in sorted(p.parent.name for p in packs.glob("*/config.json")):
            for name in ("config.json", "zones.json", "graph.json", "shelters.json", "history.json", "places.json"):
                z.write(packs / region / name, f"app/data/citypack/{region}/{name}")
        registry = ROOT / "data" / "india" / "registry.json"
        if registry.exists():
            z.write(registry, "app/data/india/registry.json")
    data = buf.getvalue()
    return data, hashlib.sha256(data).hexdigest()[:12]


def ensure_bucket(s, account: str) -> str:
    s3 = s.client("s3")
    name = f"nivara-artifacts-{account}-{REGION}"
    try:
        s3.head_bucket(Bucket=name)
    except Exception:  # noqa: BLE001
        s3.create_bucket(Bucket=name, CreateBucketConfiguration={"LocationConstraint": REGION})
        s3.put_public_access_block(Bucket=name, PublicAccessBlockConfiguration={
            "BlockPublicAcls": True, "IgnorePublicAcls": True, "BlockPublicPolicy": True, "RestrictPublicBuckets": True})
        s3.put_bucket_lifecycle_configuration(Bucket=name, LifecycleConfiguration={"Rules": [{
            "ID": "expire-old-packages", "Status": "Enabled", "Filter": {"Prefix": "lambda/"},
            "Expiration": {"Days": 30}}]})
        log(f"created private artifact bucket {name}")
    return name


def deploy_stack(s, params: dict) -> dict:
    cfn = s.client("cloudformation")
    body = (ROOT / "infrastructure" / "template.yaml").read_text(encoding="utf-8")
    p = [{"ParameterKey": k, "ParameterValue": v} for k, v in params.items()]
    try:
        cfn.describe_stacks(StackName=STACK)
        exists = True
    except cfn.exceptions.ClientError:
        exists = False
    try:
        if exists:
            cfn.update_stack(StackName=STACK, TemplateBody=body, Parameters=p, Capabilities=["CAPABILITY_IAM"])
            waiter = "stack_update_complete"
        else:
            cfn.create_stack(StackName=STACK, TemplateBody=body, Parameters=p, Capabilities=["CAPABILITY_IAM"],
                             OnFailure="DELETE", Tags=[{"Key": "project", "Value": "nivara"}])
            waiter = "stack_create_complete"
        log(f"waiting for CloudFormation ({waiter})…")
        cfn.get_waiter(waiter).wait(StackName=STACK, WaiterConfig={"Delay": 10, "MaxAttempts": 90})
    except cfn.exceptions.ClientError as err:
        if "No updates are to be performed" not in str(err):
            raise
        log("stack already up to date")
    except Exception as err:  # waiter failure: show the failing events
        events = cfn.describe_stack_events(StackName=STACK)["StackEvents"][:15] if exists else []
        for e in events:
            if "FAILED" in e["ResourceStatus"]:
                log(f"  {e['LogicalResourceId']}: {e.get('ResourceStatusReason')}")
        raise SystemExit(f"CloudFormation deployment failed: {err}")
    outputs = cfn.describe_stacks(StackName=STACK)["Stacks"][0]["Outputs"]
    return {o["OutputKey"]: o["OutputValue"] for o in outputs}


def update_code(s, fn: str, bucket: str, key: str) -> None:
    lam = s.client("lambda")
    lam.update_function_code(FunctionName=fn, S3Bucket=bucket, S3Key=key)
    lam.get_waiter("function_updated_v2").wait(FunctionName=fn)


# ----------------------------------------------------------------- post-steps

def seed_demo(api_url: str) -> None:
    creds = dict(line.split(": ", 1) for line in (DEPLOY_DIR / "responder-credentials.txt").read_text().strip().splitlines())

    def post(path, body=None, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(api_url.rstrip("/") + path, data=json.dumps(body or {}).encode(), headers=headers, method="POST")
        return json.loads(urllib.request.urlopen(req, timeout=30).read())

    token = post("/api/v1/auth/login", {"username": creds["username"], "password": creds["password"]})["token"]
    seeded = post("/api/v1/demo/reset", token=token)["seeded"]
    log(f"seeded {seeded} labelled demo reports")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="preflight only")
    ap.add_argument("--no-invoke-permission", action="store_true",
                    help="omit the lambda:InvokeFunction Function-URL permission (only if CloudFormation rejects it)")
    ap.add_argument("--skip-frontend", action="store_true")
    a = ap.parse_args()

    s = session()
    account = preflight(s)
    if a.check:
        log("preflight OK — nothing created")
        return

    sec = load_secrets()
    app_id, web_url = ensure_amplify_app(s)
    bucket = ensure_bucket(s, account)
    data, digest = build_lambda_zip()
    key = f"lambda/nivara-api-{digest}.zip"
    s.client("s3").put_object(Bucket=bucket, Key=key, Body=data, ServerSideEncryption="AES256")
    log(f"uploaded Lambda package ({len(data) // 1024} KB)")

    outputs = deploy_stack(s, {
        "CodeBucket": bucket,
        "CodeKey": key,
        "AllowedOrigins": f"{web_url},http://localhost:5173",
        "TokenSecret": sec["tokenSecret"],
        "RespondersJson": json.dumps(sec["responders"], separators=(",", ":")),
        "AddInvokeFunctionPermission": "false" if a.no_invoke_permission else "true",
    })
    update_code(s, outputs["FunctionName"], bucket, key)
    api_url = outputs["ApiUrl"]
    log(f"API: {api_url}")

    if not a.skip_frontend:
        deploy_frontend(s, app_id, api_url)
    seed_demo(api_url)

    (DEPLOY_DIR / "outputs.json").write_text(json.dumps({"apiUrl": api_url, "webUrl": web_url, "region": REGION,
                                                         "amplifyAppId": app_id, "table": outputs["TableName"],
                                                         "function": outputs["FunctionName"]}, indent=2), encoding="utf-8")
    log(f"WEB: {web_url}")
    log("running end-to-end journey against the live deployment…")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "e2e_journey.py"), "--api", api_url, "--web", web_url,
                    "--credentials", str(DEPLOY_DIR / "responder-credentials.txt")], check=True)


if __name__ == "__main__":
    main()
