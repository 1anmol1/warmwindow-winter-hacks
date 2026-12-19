# Test Results (Latest Run — 19 Dec 2026)

Environment: macOS arm64, Python 3.13.4, Node v25.2.1, Java 17.0.9, AWS SAM CLI 1.175.0, AWS `ap-south-1`.

## 1. Live AWS Cloud Smoke Test (`https://gk4w4njem4.execute-api.ap-south-1.amazonaws.com/`)
- `GET /` → `200 OK` (`2.32s` initial cold start), `GET /api/health` → `200 OK` (`0.88s`), `storage.mode = "dynamodb"`, `table = "warmwindow-prod"`, `ephemeral_storage_warning = false`.
- Static assets: JS (`200 OK`, `266,473` bytes), CSS (`200 OK`, `16,904` bytes), SVG favicon (`200 OK`, `628` bytes).
- Live Open-Meteo weather (New Delhi): `13.9°C` (feels like `13.3°C`), `is_live: true`, `is_chilly: true`.
- Visitor lifecycle on real Amazon DynamoDB: reset (`v1`), Step 1 reserve `10:15` (`v2`, confirmed), Step 2 second request (`10:30`, no double-book), Step 3 cancel (`cancelled`), unauth coordinator (`401`), demo coordinator Cold Wave (`200`).
- **6-thread Race Lab (real Amazon DynamoDB):** `confirmed_in_target_slot=1, confirmed_in_later_slot=3, waitlisted=2, conflicts=7, unique_refs=6, final_db_version=12, total_elapsed_ms=700.36`.
- **10-thread Race Lab (real Amazon DynamoDB):** `confirmed_in_target_slot=1, confirmed_in_later_slot=0, waitlisted=9, conflicts=14, unique_refs=10, final_db_version=23, total_elapsed_ms=1059.99`.

## 2. Backend, Security & Concurrency (`pytest`)
Command: `.venv/bin/python -m pytest -v`
Result: **23 passed, 0 failed, 1 warning** (3.92s) — warning is Starlette `1.11.2` deprecation for `httpx` inside `TestClient` (test-only).

## 3. Official AWS DynamoDB Local 3.3.2
- 10-thread race: `winners=1, later=4, waitlisted=5, unique_refs=10, conflicts=20, audits=11, has_ttl=True, promoted=1`.
- EventBridge sweep on `live` partition (`12:00 IST`): `expired=13, promoted=['WW-F94QECUH'], db_version=3`.

## 4. AWS SAM & Frontend Build
- `sam validate --lint --region ap-south-1`: **valid SAM Template**.
- `sam build --region ap-south-1` (Linux `aarch64` wheels via `Makefile` + `requirements-lambda.txt`): **Build Succeeded**; zero leaked dev/local directories.
- `npm --prefix frontend ci && npm --prefix frontend run build`: **PASS** — `0` TS errors, `0` npm vulnerabilities.
