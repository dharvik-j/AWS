# How to set up NIVARA

This guide takes you from an empty laptop to (A) the app running on your machine and (B) the app live on AWS. Part A needs no accounts. Part B needs an AWS account.

Commands are shown for **Windows PowerShell**. On **macOS / Linux**, use `python3` instead of `py`; everything else is the same.

---

## 0. Install the tools (once)

| Tool | Version | Windows | macOS |
|---|---|---|---|
| Git | any recent | `winget install --id Git.Git -e` | `xcode-select --install` |
| Python | 3.12 or newer | `winget install --id Python.Python.3.12 -e` | `brew install python@3.12` |
| Node.js | 20.19+ (22 recommended) | `winget install --id OpenJS.NodeJS.LTS -e` | `brew install node@22` |
| AWS CLI v2 | only for Part B | `winget install --id Amazon.AWSCLI -e` | `brew install awscli` |

Close and reopen your terminal after installing, then check:

```powershell
git --version
py --version
node --version
```

## 1. Get the code

```powershell
git clone <repository-url> nivara
cd nivara
```

The repository already contains the processed map data for the Mumbai pilot (`data/citypack/mumbai-pilot/`), so nothing has to be downloaded to run it.

---

## Part A — Run it on your laptop

You need **two terminals**, both opened in the `nivara` folder.

### A1. Backend API (terminal 1)

The backend uses only the Python standard library — there is nothing to install to run it.

Create your own local responder account (this writes `backend/.env`, which is never committed):

```powershell
py backend/scripts/make_responder.py demo-responder
```

The password is generated randomly and saved to `backend/.localdata/responder-credentials.txt`. Open that file to see it.

Start the API:

```powershell
py backend/app/local_server.py
```

You should see `NIVARA API on http://localhost:8000`. Leave it running. Data you create (reports, verifications, closures) is saved in `backend/.localdata/store.json`.

### A2. Frontend (terminal 2)

```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**. The map, zones and roads should appear within a few seconds.

### A3. Load the demo reports (optional, recommended)

1. In the app, open the **Responder** tab.
2. Sign in with `demo-responder` and the password from `backend/.localdata/responder-credentials.txt`.
3. Click **Reset demo data**. Six clearly labelled demo reports appear on the map.

### A4. Try the main flows

- **Report** tab → *Pick on map* → choose a depth → *Send report* (appears as UNVERIFIED).
- **Responder** tab → *Verify* it → the zone's index rises.
- **Simulate** tab → *Start simulation* → *Very heavy*.
- **Route** tab → Start *Dadar East*, Destination *Kurla*, *Drive*.
- **Simulate** tab → *Close roads on the map* → click a road on the cyan route → the route re-plans.
- **Shelters** tab → *Pick on map* → ranked shelters with reasons.

### A5. Run the tests

```powershell
py -m pip install -r backend/requirements-dev.txt
cd backend
py -m pytest -q
cd ../frontend
npm test
cd ..
py scripts/e2e_journey.py --api http://localhost:8000 --web http://localhost:5173 --credentials backend/.localdata/responder-credentials.txt
```

Expected: 60 backend tests, 20 frontend tests and 11/11 end-to-end checks pass (the end-to-end script needs both servers from A1 and A2 running).

---

## Part B — Deploy to AWS

Deploys to the Mumbai region (`ap-south-1`): a Lambda function with a public URL, a DynamoDB table, a private S3 bucket for the code package, and Amplify Hosting for the website. All of it is serverless; nothing runs when nobody uses the app.

### B1. Create a deploy user (AWS console, once)

The deploy script refuses to run with root (main account) credentials.

1. Sign in at https://console.aws.amazon.com.
2. Open **IAM → Users → Create user**. Name: `nivara-deployer`. Tick *Provide user access to the AWS Management Console* and set a password. Note the sign-in URL shown.
3. Permissions: *Attach policies directly* → **AdministratorAccess**. (Remove it after the hackathon.)
4. Recommended: **Billing → Budgets → Create budget → Zero spend budget**, with your email, so you are told if anything costs money.

### B2. Sign the AWS CLI in

```powershell
aws login
```

Sign in as `nivara-deployer` in the browser and choose region `ap-south-1`.

If `aws login` is not available in your CLI version: IAM → Users → `nivara-deployer` → *Security credentials* → *Create access key* (use case: CLI), then run `aws configure` and paste the keys **into your terminal only** (region `ap-south-1`, output `json`).

Check:

```powershell
aws sts get-caller-identity
```

The ARN should end in `user/nivara-deployer`.

### B3. Deploy

```powershell
py -m pip install -r infrastructure/requirements.txt
py infrastructure/deploy/deploy.py --check
py infrastructure/deploy/deploy.py
```

`--check` only confirms your credentials and creates nothing. The full run takes a few minutes. It:

1. generates a token secret and a responder password into `.deploy/` (never committed),
2. creates the Amplify app, the artifact bucket and the CloudFormation stack `nivara`,
3. builds and uploads the website,
4. loads the labelled demo reports,
5. runs the end-to-end checks against the live site.

At the end it prints **`WEB: https://main.<id>.amplifyapp.com`** — the live URL — and saves it in `.deploy/outputs.json`. The live responder password is in `.deploy/responder-credentials.txt`; share it privately.

Run the same command again to redeploy after code changes. Redeploy **from the same machine**, because `.deploy/` holds the secrets.

### B4. Remove everything (after the hackathon)

1. AWS console → **CloudFormation** → delete stack `nivara`.
2. **DynamoDB** → delete the table whose name starts with `nivara` (kept on purpose when the stack is deleted).
3. **Amplify** → delete app `nivara`.
4. **S3** → empty and delete bucket `nivara-artifacts-…`.
5. **IAM** → delete user `nivara-deployer`.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `py` is not recognised (macOS/Linux) | Use `python3` |
| `Port 8000 is in use` | Stop the other program, or `$env:PORT=8001` before starting the API and set `VITE_API_URL=http://localhost:8001` in `frontend/.env.local` |
| Map is blank / "Cannot reach the NIVARA server" | The API (terminal 1) is not running, or `VITE_API_URL` points to the wrong address |
| Basemap tiles missing | No internet or OpenStreetMap tiles blocked; zones, roads and markers still work |
| Rainfall shows UNAVAILABLE or STALE | Open-Meteo could not be reached; the app keeps working with lowered confidence |
| Responder sign-in fails locally | Re-run `py backend/scripts/make_responder.py demo-responder` and restart the API |
| Deploy says "No AWS credentials found" | Do step B2 in the same terminal |
| Deploy refuses root credentials | Sign in as `nivara-deployer`, not the account email |
| CloudFormation fails on `InvokedViaFunctionUrl` | `py infrastructure/deploy/deploy.py --no-invoke-permission` |

## Rebuilding the map data (optional)

All map data is already in the repository. Only needed to add a city or refresh OpenStreetMap data:

```powershell
py pipeline/build_citypack.py --region chennai-south     # one region; configs are in pipeline/regions/
py pipeline/build_india_registry.py                      # states, districts and cities of India
```

They download from the OpenStreetMap Overpass API and elevation from Open-Meteo (cached in `pipeline/.cache/`). Overpass sometimes rate-limits; the scripts retry automatically. To add a city, follow [docs/region-onboarding.md](docs/region-onboarding.md).

## What is not in the repository (by design)

| Not included | Why | How it is recreated |
|---|---|---|
| `backend/.env`, `backend/.localdata/` | Local secrets and local data | `make_responder.py` (A1) |
| `.deploy/` | AWS secrets and responder password | Generated by the deploy script (B3) |
| `node_modules/`, `frontend/dist/`, `frontend/public/data/` | Generated | `npm install`; data is copied automatically by `npm run dev` / `npm run build` |
| `pipeline/.cache/` | Raw downloads | Re-downloaded by the pipeline if you rebuild |
