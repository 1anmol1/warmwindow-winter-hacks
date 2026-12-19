# Deployment Status (Accurate Snapshot)

Last updated: **19 December 2026, 20:25 IST**

| Target | Status | Details / Blocker |
| --- | --- | --- |
| **Local Server (`http://127.0.0.1:8000`)** | **LIVE & VERIFIED** | Running via `.venv/bin/python run.py` serving built React SPA + FastAPI API + live Open-Meteo weather. |
| **Official AWS DynamoDB Local 3.3.2** | **VERIFIED LOCALLY** | Extracted to `.dynamodb-local/` (gitignored). Passed 10-thread concurrency race (`1` winner, `19` conflicts resolved, `11` audit rows). |
| **GitHub Repository** | **Updated & Checking Push** | `https://github.com/1anmol1/warmwindow-winter-hacks` (public). Preserves all 4 original commits from Dec 19, 2026. |
| **Render Public Web Service** | **Blocked on User Auth** | `render` CLI v2.6.1 is installed, but `render whoami` returned `unauthorized`. Blueprint is ready in `render.yaml`. |
| **AWS Cloud (Lambda / API GW / DynamoDB)** | **Blocked on User Creds** | `aws` CLI v2.40.3 is installed, but `aws sts get-caller-identity` returned `InvalidClientTokenId`. SAM template is ready in `template.yaml`. |

## Exact Commands to Finish Render Deployment (Free Tier)

1. Run `render login` in your terminal and authorize via browser.
2. Push your repo (if not already pushed), then open [Render Dashboard → New → Blueprint](https://dashboard.render.com/blueprints).
3. Select `1anmol1/warmwindow-winter-hacks` — Render auto-reads `render.yaml` (`free` plan, health check `/api/health`, auto-generates `SESSION_SECRET`).
4. Optional: to attach **real AWS DynamoDB cloud**, add `DATABASE_MODE=dynamodb`, `DYNAMODB_TABLE_NAME`, `AWS_REGION=ap-south-1`, `AWS_ACCESS_KEY_ID`, and `AWS_SECRET_ACCESS_KEY` (least-privilege IAM user!) inside Render Environment Variables.
5. Verify the assigned URL (`https://<service>.onrender.com/api/health` and homepage).

## Free-Tier Limitations to Disclose
- Render's free web service sleeps after ~15 minutes of inactivity (30–50s cold start on first request).
- Without live AWS DynamoDB attached, Render's local SQLite file is **ephemeral** across restarts/deploys.
