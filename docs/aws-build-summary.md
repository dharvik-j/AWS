# AWS build summary

> **Deployment status:** the infrastructure is defined in `infrastructure/template.yaml` and deployed by `infrastructure/deploy/deploy.py`. As of this writing it has **not yet been deployed** because no AWS credentials were available on the build machine. This section is updated with the live URLs once the deploy script and its live end-to-end check pass.

NIVARA runs entirely on serverless, pay-per-use AWS services in **ap-south-1 (Mumbai)**. Nothing runs while nobody uses the app: no EC2, no NAT gateway, no containers, no managed database server, no AI inference endpoint.

## Services and responsibilities

| Service | Responsibility | Why this service |
|---|---|---|
| **AWS Lambda** (`nivara-api`, Python 3.12, arm64, 1024 MB, 20 s) | The whole API: risk engine, A* routing, shelter ranking, scenario simulation, report intake, responder auth | Python geospatial/graph code without servers; scales to zero; a 1.4 MB package (three regions + the India registry) with no native dependencies |
| **Lambda Function URL** (auth NONE, CORS allow-list) | Public HTTPS endpoint for the API | Simplest public entry point; CORS restricted to the Amplify origin (+ localhost for development) |
| **Amazon DynamoDB** (single table, provisioned 5 RCU / 5 WCU, TTL) | Persistent reports, audit trail, road closures, rainfall cache, rate-limit counters | Serverless key-value store with conditional writes (safe verify/reject) and TTL clean-up; provisioned capacity stays inside the always-free allowance and cannot overspend |
| **AWS Amplify Hosting** | Serves the built React app and static GeoJSON over HTTPS/CDN | Public URL in one step; manual zip deployments, no build servers needed |
| **Amazon S3** (private artifact bucket) | Stores the Lambda deployment package | CloudFormation deploys Lambda code from S3; Block Public Access on, 30-day lifecycle |
| **Amazon CloudWatch** | Lambda logs (7-day retention, JSON lines with request ids) and an errors alarm | Debugging and evidence of operation at negligible cost |
| **AWS IAM** | Execution role limited to one table's item operations and the function's own log group | Least privilege |
| **AWS CloudFormation** | Infrastructure as code for the backend | Repeatable, reviewable deployment |

## How they interact

1. The browser loads the app and the static road/zone geometry from Amplify Hosting.
2. The app calls the Function URL; Lambda reads/writes DynamoDB and, at most every 15 minutes, fetches rainfall from Open-Meteo, caching it in DynamoDB.
3. The road graph and zone attributes ship inside the Lambda package and load once per container (~60 ms), so routing needs no database reads.
4. Responder actions carry a bearer token signed by the Lambda; verification is a conditional DynamoDB update plus an audit item.

## Deployment process

```powershell
py -m pip install boto3
py infrastructure/deploy/deploy.py --check
py infrastructure/deploy/deploy.py
```

The script: verifies the caller (refuses root credentials) → generates secrets into `.deploy/` (gitignored) → creates the Amplify app to learn its URL → uploads the Lambda package to the private bucket → creates/updates the CloudFormation stack with that URL as the CORS origin → builds the frontend with the API URL → deploys it to Amplify → seeds labelled demo reports → runs `scripts/e2e_journey.py` against the live URLs.

## Cost and Free Tier assumptions

AWS accounts created after 15 July 2025 choose a Free plan (credit-based, up to 6 months) or a Paid plan. The figures below are assumptions to verify on the AWS Billing → Free Tier page; no pricing is quoted here.

| Service | Expected monthly use (demo + judging) | Allowance |
|---|---|---|
| Lambda | ≈ 50k requests, ≈ 15k GB-s | Always free: 1M requests and 400k GB-s per month |
| DynamoDB | 5 RCU / 5 WCU provisioned, MBs of storage | Always free: 25 GB, 25 RCU, 25 WCU |
| Amplify Hosting | ≈ 10 MB stored, a few GB served, no build minutes (manual deploys) | Draws Free-plan credits; expected to be a small fraction |
| S3 | < 5 MB | Credits; negligible |
| CloudWatch | < 1 GB logs, 1 alarm | Within free allowances |

Recommended guardrail: create an AWS Budget with an email alert at a few dollars before deploying. Joining AWS Organizations upgrades a Free-plan account to the Paid plan — the deploy script does not do this.

## Services considered and not used

| Service | Reason |
|---|---|
| Amazon API Gateway | The Function URL covers the prototype's needs; API Gateway is the upgrade path for JWT authorizers and per-route throttling |
| Amazon Cognito | Few, admin-created responder accounts; server-side PBKDF2 + signed tokens provide real authorisation without another service. Upgrade path for production |
| Amazon EventBridge Scheduler | Replaced by a lazy 15-minute rainfall cache, so there are no idle invocations |
| Amazon Location Service | Its routing cannot apply our own per-segment flood penalties |
| Amazon SageMaker / Bedrock | No labelled training data for a model, and no decision an LLM would improve |
| EC2, RDS, ECS/EKS, NAT Gateway | Always-on cost and operational overhead without benefit here |
