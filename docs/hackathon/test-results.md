# Test Results (Latest Run — 19 Dec 2026)

Environment: macOS arm64, Python 3.13.4, Node v25.2.1, Java 17.0.9.

## 1. Backend, Security & Concurrency (`pytest`)
Command: `.venv/bin/python -m pytest -v`
Result: **23 passed, 0 failed, 1 warning** (3.92s)

Warning note: Starlette 1.11.2 emits a deprecation warning recommending `httpx2` instead of `httpx` inside `TestClient`. This is an upstream Starlette/httpx warning and does not affect runtime or production serving.

## 2. Official AWS DynamoDB Local 3.3.2
- 10-thread barrier race for last `10:15 IST` accessible seat:
  `winners=1, later=4, waitlisted=5, unique_refs=10, conflicts=20, audits=11, has_ttl=True, promoted=1`
- EventBridge sweep on non-sandbox `live` partition at `12:00 IST`:
  `expired=13, promoted=['WW-F94QECUH'], db_version=3`

## 3. Frontend Build & Audit
Command: `npm --prefix frontend ci && npm --prefix frontend run build`
Result: **PASS** — 0 TypeScript errors, 0 npm vulnerabilities, built in `796ms` (`dist/assets/index-*.js` 266.47 kB / 81.40 kB gzip).

## 4. AWS SAM Validation & Build
Command: `SAM_CLI_TELEMETRY=0 sam validate --lint --region ap-south-1 && SAM_CLI_TELEMETRY=0 sam build --region ap-south-1`
Result: **PASS** — `aws-sam-cli 1.175.0` reports `template.yaml is a valid SAM Template` and `Build Succeeded` for both `QueueFunction` (includes `frontend/dist/`) and `SweepFunction` (`python3.13`, `arm64`, clean `Makefile` build excluding `_local/`, `.dynamodb-local/`, `node_modules/`, `docs/`, `tests/`).

*(Note: local macOS builds produce macOS `arm64` wheels; run `sam build --use-container` or build on Linux before `sam deploy` so `pydantic-core` ships Linux `manylinux` wheels for AWS Lambda.)*

## 5. Not Run Yet
- Live AWS cloud deployment (`sam deploy --guided` / DynamoDB cloud) & Render staging: waiting on user credentials / Render Blueprint setup.
