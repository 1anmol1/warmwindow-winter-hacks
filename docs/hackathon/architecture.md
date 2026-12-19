# WarmWindow 2.0 — Technical Architecture

## System Overview

```mermaid
flowchart TD
  B[React 18 + TypeScript SPA] -->|REST JSON /api/*| F[FastAPI Application]
  F --> MW[Security Headers, Rate Limiter, Size Caps]
  MW --> AUTH[HMAC Capability & Coordinator Auth]
  MW --> ENG[Deterministic Allocation & Recommendation Engine]
  MW --> WX[Open-Meteo Weather Client — TTL Cache + Fallback]
  ENG --> ST[Boto3 Store — Optimistic CAS + Backoff/Jitter]
  ST -->|local_adapter| LA[Custom SQLite Protocol Adapter]
  ST -->|dynamodb_local| DL[Official AWS DynamoDB Local 3.3.2]
  ST -. dynamodb .-> DDB[Amazon DynamoDB Cloud]
  APIGW[AWS API Gateway HTTP API] -. template.yaml .-> L[AWS Lambda + Mangum]
  L -.-> F
```

## Module Structure

- `app/config.py` — Environment-driven settings & honest `resolved_database_mode()`
- `app/auth.py` — SHA-256 manage key hashing, HMAC-signed visitor/coordinator tokens, unguessable `WW-` refs
- `app/models.py` — Strict Pydantic v2 request schemas
- `app/engine.py` — 4 fictional venues, protected seat pools (`standard`, `accessible`, `companion`), atomic pairing, explicit state machine, starvation-aware FIFO waitlist promotion, explainable recommendation engine, live analytics
- `app/weather.py` — Optional Open-Meteo integration (coarse coords, 4s timeout, 15-min cache, honest fallback)
- `app/store.py` — Real Boto3 DynamoDB client, composite `pk`/`sk`, conditional `PutItem`, bounded exponential backoff + full jitter, append-only `EVENT#` audit writes/queries
- `app/local_dynamo.py` — Narrow local SQLite-backed DynamoDB protocol adapter for zero-setup dev/CI
- `app/main.py` — FastAPI server, API routes, isolated judge demo sandbox, real multi-threaded Race Lab, static SPA serving
- `app/web.py` — Mangum AWS Lambda handler wrapping the same FastAPI app
- `frontend/src/` — React 18 + TypeScript + Vite SPA with custom calm civic CSS design system, EN/HI/MR i18n, senior-friendly mode, QR tickets

## Key Tradeoffs & Scaling Notes

1. **Single-item versioned state per `(session, venue, date)`:** Guarantees atomic seat allocation + waitlist promotion in one conditional `PutItem` with zero distributed locks. Tradeoff: under very heavy traffic on a single busy municipal hall, contention increases and DynamoDB's 400 KB item size cap bounds reservation count per day. Scaling path: shard by 15-minute window + `TransactWriteItems` across bookings and seat counters, plus DynamoDB TTL for expired sessions.
2. **No opaque AI triage:** Accessibility priority is explicit and human-auditable via protected seat categories rather than asking visitors for medical data or letting an LLM rank urgency.
3. **Isolated judge sessions:** Each visitor/judge browser gets a random `s-<hex>` session ID scoped inside `pk = SESSION#<sid>#VENUE#<vid>`, preventing accidental interference across simultaneous evaluators.
