# Actual Test & Verification Results — WarmWindow 2.0

Recorded: **19 December 2026** (IST), macOS arm64, Python 3.13.4, Node v25.2.1, Java 17.0.9.

---

## 1. Automated Backend & Concurrency Suite (`pytest`)

Command:
```sh
.venv/bin/python -m pytest -v
```

Result: **17 passed, 0 failed, 1 deprecation warning** (2.67s)

Tests verified:
- `test_standard_never_consumes_protected_accessible_seat` — PASS
- `test_companion_atomic_pairing` — PASS
- `test_fifo_waitlist_and_non_blocking_compatibility` — PASS
- `test_earliest_arrival_constraint_on_promotion` — PASS
- `test_idempotency_key_prevents_duplicate_booking` — PASS
- `test_state_machine_and_invalid_transitions` — PASS
- `test_idempotent_repeated_cancellation` — PASS
- `test_reschedule_releases_old_slot_and_promotes_waitlist` — PASS
- `test_expiry_and_no_show_promote_waitlist` — PASS
- `test_capacity_hold_and_operating_hours_guards` — PASS
- `test_recommendation_explains_choice_and_cold_wave_buffer` — PASS
- `test_invalid_inputs_rejected` — PASS
- `test_weather_failure_falls_back_honestly` — PASS
- `test_concurrent_last_accessible_seat_10_threads` — PASS
- `test_persistence_across_store_instances_and_audit_query` — PASS
- `test_temporary_storage_error_surfaces_cleanly` — PASS
- `test_api_full_lifecycle_security_and_session_isolation` — PASS

*(Warning: Starlette deprecation notice regarding `httpx` vs `httpx2` inside `TestClient`.)*

---

## 2. Official AWS DynamoDB Local 3.3.2 Verification (Live JVM)

Command:
```sh
java -Djava.library.path=.dynamodb-local/DynamoDBLocal_lib -jar .dynamodb-local/DynamoDBLocal.jar -inMemory -sharedDb -port 8003
# Exercised app.store.Store(mode="dynamodb_local") with 10 barrier-synchronized threads
```

Observed output:
```text
DDB_LOCAL_HEALTH: {'ok': True, 'mode': 'dynamodb_local', 'mode_label': 'AWS DynamoDB Local (Official JAR via Boto3)', 'table': 'warmwindow-ddb-local-verify'}
DDB_LOCAL_RACE: winners=1 later=4 waitlisted=5 unique_refs=10 conflicts_resolved=19 audit_rows=11
DDB_LOCAL_PROMOTED_COUNT: 1
DDB_LOCAL_VERIFICATION: PASS
```

Real issue found & fixed during verification:
- Hyphenated dummy `aws_access_key_id="local-dev-key"` caused `UnrecognizedClientException` in DynamoDB Local 3.3.2. Fixed in `app/store.py` to use alphanumeric `fakeMyKeyId` / `fakeSecretAccessKey`.

---

## 3. Frontend Type-Check, Production Build & Dependency Audit

Commands:
```sh
npm --prefix frontend install   # -> 0 vulnerabilities
npm --prefix frontend run build # -> tsc && vite build
```

Result: **PASS** — zero TypeScript errors, 1,635 modules transformed, built in **763 ms**:
- `dist/index.html` — 1.40 kB (gzip 0.67 kB)
- `dist/assets/index-*.css` — 16.90 kB (gzip 4.03 kB)
- `dist/assets/index-*.js` — 263.55 kB (gzip 80.68 kB)

---

## 4. Live Local HTTP, Security Headers & Weather Verification

- `GET /api/health` → `200 OK`, `status: "ok"`, storage mode honestly reported.
- `HEAD /api/health` & `HEAD /` → `200 OK` (fixed from initial `405`).
- Security headers present on responses: `x-content-type-options: nosniff`, `x-frame-options: DENY`, `referrer-policy: strict-origin-when-cross-origin`, `permissions-policy`, `content-security-policy`.
- Live Open-Meteo weather check:
  - Pune: `25.5°C`, Overcast, `is_live: true`, `is_chilly: false`.
  - New Delhi: `14.6°C` (feels like `14.2°C`), Mainly clear, `is_live: true`, `is_chilly: true` (triggers chilly-weather recommendation guidance).

---

## 5. Visual Browser Screenshots & Limitations

- Captured real headless Google Chrome screenshots:
  - `docs/screenshots/desktop-full.png` (`1440×2100`) — inspected visually; clean layout, zero overlap, accurate recommendation highlighting.
  - `docs/screenshots/tablet-home.png` (`768×1024`) — inspected visually; clean single-column hero & weather strip, zero overflow.
- **Not yet verified / limitations:**
  - Interactive browser click-through via Chrome DevTools remote debugging was blocked because Chrome remote debugging wasn't enabled on the host browser profile.
  - `axe-core` automated accessibility scan was not run (manual semantic/WCAG 2.2 AA review performed).
  - Live AWS cloud deployment (`template.yaml` / Amazon DynamoDB cloud) was not tested (no valid AWS credentials configured).
  - Render cloud deployment was not executed yet (`render whoami` returned `unauthorized`).
