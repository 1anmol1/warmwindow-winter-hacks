# Test Results (Latest Run — 19 Dec 2026)

Environment: macOS arm64, Python 3.13.4, Node v25.2.1, Java 17.0.9, AWS SAM CLI 1.175.0, AWS `ap-south-1`.

## 1. Live AWS Cloud Smoke Test (`https://gk4w4njem4.execute-api.ap-south-1.amazonaws.com/`)
- `GET /` → `200 OK` (`2.32s` initial cold start), `GET /api/health` → `200 OK` (`0.88s`), `storage.mode = "dynamodb"`, `table = "warmwindow-prod"`, `ephemeral_storage_warning = false`.
- Static assets: JS (`200 OK`, `266,473` bytes), CSS (`200 OK`, `16,904` bytes), SVG favicon (`200 OK`, `628` bytes).
- Live Open-Meteo weather (New Delhi): `13.9°C` (feels like `13.3°C`), `is_live: true`, `is_chilly: true`.
- **Try Demo `waitlist_promotion` scenario (live DynamoDB):** `WW-MYCPKSAD` (`10:15`) → `WW-4WHBV72W` (`waiting`) → cancel → auto-promoted `WW-4WHBV72W` to `10:15 IST`.
- **Normal `last_accessible` spillover + companion pairing + My Pass + reschedule + check-in + coordinator:** PASS (`403` bad key, `404` cross-session, `401` unauth coordinator, `403` cross-session coordinator, `200` Cold Wave & complete).
- **10-thread Race Lab (real Amazon DynamoDB):** `confirmed_in_target_slot=1, confirmed_in_later_slot=4, waitlisted=5, conflicts=10, unique_refs=10, final_db_version=11, total_elapsed_ms=1256.06`.
- **10 simultaneous external HTTPS user requests (`POST /api/reservations`):** `statuses={201}, winners=1, waiting=9, unique_refs=10, wall_ms=4115.7`.

## 2. Backend, Security & Concurrency (`pytest`)
Command: `.venv/bin/python -m pytest -v`
Result: **24 passed, 0 failed, 1 warning** (4.00s) — warning is Starlette `1.11.2` deprecation for `httpx` inside `TestClient` (test-only).

## 3. Official AWS DynamoDB Local 3.3.2
- 10-thread race: `winners=1, later=4, waitlisted=5, unique_refs=10, conflicts=20, audits=11, has_ttl=True, promoted=1`.
- EventBridge sweep on `live` partition (`12:00 IST`): `expired=13, promoted=['WW-F94QECUH'], db_version=3`.

## 4. AWS SAM & Frontend Build
- `sam validate --lint --region ap-south-1`: **valid SAM Template**.
- `sam build --region ap-south-1` (Linux `aarch64` wheels via `Makefile` + `requirements-lambda.txt`): **Build Succeeded**; zero leaked dev/local directories.
- `npm --prefix frontend ci && npm --prefix frontend run build`: **PASS** — `0` TS errors, `0` npm vulnerabilities.
