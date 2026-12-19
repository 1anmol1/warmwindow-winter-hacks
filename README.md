# WarmWindow — A warmer way to wait

<p align="left">
  <img src="frontend/public/favicon.svg" alt="WarmWindow logo" width="48" height="48" />
</p>

An elderly person or their caregiver reserves a warm indoor seat for a 15-minute window instead of standing outside in the cold.

- **Live App (AWS API Gateway + Lambda + DynamoDB, `ap-south-1`):** https://gk4w4njem4.execute-api.ap-south-1.amazonaws.com/
- **Demo Video (YouTube):** https://youtu.be/uIkO-qDBmF0
- **GitHub:** https://github.com/1anmol1/warmwindow-winter-hacks
- **Stack:** Python (FastAPI, Mangum, Boto3), React + TypeScript + Vite, Amazon DynamoDB, AWS Lambda, API Gateway HTTP API, EventBridge, CloudWatch Logs, AWS SAM (`template.yaml`)

---

## The problem and who it is for

On cold mornings in India, people visiting pension offices, municipal centres, community halls, or public libraries often arrive early and wait outside because indoor rooms only hold a few seats. For elderly visitors, people with mobility limitations, and caregivers, standing outside in winter air or fog is unnecessarily uncomfortable.

WarmWindow coordinates limited indoor waiting capacity across staggered 15-minute IST windows. A visitor chooses a centre, picks their earliest arrival time and seating type, and leaves home knowing a seat is waiting — with no names, phone numbers, Aadhaar, addresses, or medical details collected.

---

## What it does

- **Protected accessible seating:** Tracks `standard`, `accessible`, and `companion` seats separately. Standard bookings never consume protected accessible seats, and accessible + companion seats allocate atomically.
- **Cold-exposure-aware recommendations:** Scores candidate 15-minute windows using open capacity, indoor crowding, walking/travel buffer, venue winter mode (`Normal`, `Winter Watch`, or `Cold Wave` +5 min), and live coarse weather from Open-Meteo (with honest fallback when offline).
- **Fair FIFO waitlist promotion:** Cancelling, completing, expiring, or marking a seat as no-show automatically promotes the oldest compatible waiting request. A blocked earlier request does not stall a later compatible one.
- **Anonymous QR passes & caregiver booking:** Issues unguessable `WW-` references with SHA-256 hashed manage keys, HMAC-signed visitor tokens, idempotency keys, downloadable SVG passes, and check-in / reschedule / cancel controls.
- **Built for readability:** English, हिन्दी (Hindi), and मराठी (Marathi) cover the visitor booking flow; Coordinator, Demo, and AWS views are currently English (labelled in the selector). Includes a one-click Large text mode and keyboard-accessible controls.

| Desktop (`1440×2100`) | Tablet (`768×1024`) |
| --- | --- |
| ![WarmWindow desktop view](docs/screenshots/desktop-full.png) | ![WarmWindow tablet view](docs/screenshots/tablet-home.png) |

---

## Where AWS fits

Every reservation, cancellation, check-in, capacity edit, and expiry sweep runs through **Boto3 / Botocore** against the Amazon DynamoDB protocol:

- **Amazon DynamoDB (key design):** Each `(session, venue, date)` queue state lives under `pk = SESSION#<sid>#VENUE#<vid>`, `sk = DATE#<YYYY-MM-DD>`. Append-only audit entries share the same partition key (`sk = EVENT#<ISO-UTC>#<version>`) so reads use consistent `GetItem` and `Query` with zero full-table scans.
- **Optimistic concurrency control:** Every write sends `ConditionExpression="attribute_not_exists(pk)"` (version 0) or `"#v = :v"` (version > 0). On `ConditionalCheckFailedException`, `app/store.py` reloads fresh state and retries up to 16 times using bounded exponential backoff with full jitter.
- **Production fail-closed safety:** When `APP_ENV=production`, the app refuses to start without `SESSION_SECRET` and refuses to fall back to local SQLite unless `ALLOW_SQLITE_FALLBACK=true` is explicitly set for temporary staging. Tables are never auto-created in production.
- **DynamoDB TTL:** Isolated judge sandbox partitions (`s-*`) carry a numeric `ttl` attribute (default 48 hours) so DynamoDB cleans up old test sessions automatically.
- **AWS SAM (`template.yaml`):** Defines API Gateway HTTP API (with distributed request throttling), Lambda (`Mangum` serving both `/api/*` and the built React app), DynamoDB (`PAY_PER_REQUEST`, `ap-south-1`), a 5-minute **EventBridge** scheduled Lambda (`app/sweep.py`) that expires overdue non-sandbox reservations and promotes waitlists, and 7-day **CloudWatch** log retention.

```mermaid
flowchart LR
  U[React + TypeScript SPA] --> API[FastAPI / API Gateway + Lambda]
  API --> ENG[Allocation & Weather Engine]
  ENG --> B3[Boto3 Conditional PutItem]
  B3 --> DDB[(DynamoDB / DynamoDB Local)]
  EB[EventBridge 5-min Schedule] --> SW[Sweep Lambda]
  SW --> B3
  API -. logs .-> CW[CloudWatch Logs]
```

**Verified live on real Amazon DynamoDB (`warmwindow-prod`, `ap-south-1`):**
- **Dedicated Try Demo promotion flow:** `WW-MYCPKSAD` confirmed `10:15 IST` → `WW-4WHBV72W` waitlisted → cancelled first pass → `WW-4WHBV72W` auto-promoted to `10:15 IST`.
- **10-thread Race Lab (real DynamoDB):** `1` winner (`10:15 IST`), `4` moved to later windows, `5` waitlisted, `10` `ConditionalCheckFailedException` conflicts recovered, `10` unique refs, DB `v11`, `1256.06 ms`.
- **10 simultaneous external HTTPS user requests:** all `10` returned `201` (`1` winner at `10:15 IST`, `9` waitlisted, `10` unique refs).

**Verified local runs (official AWS DynamoDB Local 3.3.2):**
- 10-thread race: `1` winner, `4` later-window moves, `5` waitlisted, `20` conflicts recovered, `11` `EVENT#` audit items queried, `1` auto-promotion on release, `ttl` verified on sandbox item.
- EventBridge sweep on `live` partition (`12:00 IST`): `13` overdue bookings expired, `1` waitlisted visitor promoted.

---

## Try the demo

1. Open the app and click **Try Demo** (each browser gets an isolated sandbox partition).
2. Click **Step 1 — Reserve 10:15** (loads the dedicated promotion scenario where `10:15 IST` is the final accessible seat, then reserves it).
3. Click **Step 2 — Send 2nd request** to watch it genuinely join the **waiting list** instead of double-booking or spilling forward.
4. Click **Step 3 — Release & promote** to free `10:15 IST` and watch the waiting request get **promoted automatically**.
5. Scroll down to test **6 or 10 simultaneous requests** for the same last seat (click **Show technical details** for DB versions, conflict counts, and timings).

---

## Run it locally

### Option A — Quick start (offline SQLite adapter, no AWS account needed)

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
python run.py
```

Open `http://127.0.0.1:8000` (API docs: `http://127.0.0.1:8000/api/docs`).

### Option B — Against official AWS DynamoDB Local (Java 17+)

```sh
java -Djava.library.path=.dynamodb-local/DynamoDBLocal_lib \
  -jar .dynamodb-local/DynamoDBLocal.jar -inMemory -sharedDb -port 8001

# Second terminal:
DATABASE_MODE=dynamodb_local DYNAMODB_ENDPOINT_URL=http://127.0.0.1:8001 python run.py
```

### Tests

```sh
python -m pytest -v
```

Latest run: **24 passed, 0 failed** (1 Starlette `httpx` deprecation warning). Summary in [`docs/hackathon/test-results.md`](docs/hackathon/test-results.md).

---

## Honest limitations

- All four venues (`Pune`, `New Delhi`, `Lucknow`, `Amritsar`) are fictional demonstration data. A waiting seat is not a guaranteed government counter appointment.
- No SMS or WhatsApp notifications are sent, and no real service-centre hardware is connected.
- Each `(session, venue, date)` queue state is stored in one versioned DynamoDB item. That keeps single-centre allocation atomic, but high-traffic production centres would shard by 15-minute window and use `TransactWriteItems` to avoid write contention and DynamoDB's 400 KB item limit.
- Rate limiting and Open-Meteo weather caching are in-memory per process; on multi-instance Lambda, API Gateway HTTP API throttling provides the primary distributed rate limit.
- First request after idle time experiences an AWS Lambda cold start (~1–3 seconds).

---

## What was built during Winter Hacks vs. earlier prototype

All commits currently in this repository are dated **19 December 2026** (within the Dec 17–20 event window): four initial v1 commits (stdlib HTTP server + basic Boto3 local adapter + static UI) followed by the WarmWindow 2.0 refactor (FastAPI, React/TS, composite-key DynamoDB Local verification, EventBridge sweep, TTL, security hardening, EN/HI/MR booking flow). *(If any earlier planning or prior prototype work happened before Dec 17, I will confirm and document it here explicitly.)*

---

## AI assistance disclosure, credits and license

- **Participant:** Anmol Patil (solo entry, final-year B.Tech CSE, May 2027).
- **AI tools disclosed:** OpenAI ChatGPT assisted with the initial v1 prototype; Google Antigravity (Gemini) assisted with the WarmWindow 2.0 refactor, cleanup, tests, DynamoDB Local verification, and documentation. Details in [`docs/hackathon/ai-disclosure.md`](docs/hackathon/ai-disclosure.md). I am reviewing and verifying all code and flows myself before submission.
- **Third-party credits:** [Boto3 / Botocore](https://github.com/boto/boto3) (Apache-2.0), [AWS DynamoDB Local](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.html), [FastAPI](https://fastapi.tiangolo.com/) (MIT), [React](https://react.dev/) (MIT), [Lucide Icons](https://lucide.dev/) (ISC), [`qrcode`](https://github.com/soldair/node-qrcode) (MIT), and live weather data by [Open-Meteo](https://open-meteo.com/) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
- **Independence:** Completely independent student project. No employer code, data, or credentials are used.
- **License:** MIT — see [`LICENSE`](LICENSE).
