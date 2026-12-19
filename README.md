# WarmWindow 2.0 — A warmer way to wait

<p align="left">
  <img src="frontend/public/favicon.svg" alt="WarmWindow logo" width="56" height="56" />
</p>

**Nobody should have to stand in the cold just to get their turn.**

> **AWS Winter Hacks 2026** (WeMakeDevs × AWS Builder Center) · Solo Entry Prototype by **Anmol Patil** (B.Tech CSE, Class of 2027)

WarmWindow is a winter-aware, accessibility-first indoor waiting and arrival coordination platform. It helps elderly visitors, people with mobility limitations, caregivers, and everyday residents avoid standing outside crowded public-service centres on cold winter mornings — by coordinating limited indoor seating across staggered **15-minute windows (IST)** using **Boto3 optimistic concurrency control** over the **Amazon DynamoDB** protocol.

---

## Status & Links

| Item | Status / Link |
| --- | --- |
| **GitHub Repository** | https://github.com/1anmol1/warmwindow-winter-hacks |
| **Live Public Deployment (Render)** | Pending Render CLI login / deployment (blueprint ready in [`render.yaml`](render.yaml)) |
| **Demo Video (≤ 3 min, YouTube)** | Pending recording — exact script ready in [`docs/hackathon/demo-video-script.md`](docs/hackathon/demo-video-script.md) |
| **Local Default Storage Mode** | Boto3 SDK + Custom Local SQLite Adapter (zero setup) |
| **Official AWS Tooling Verified** | **AWS DynamoDB Local 3.3.2** (Java JAR) — 10-thread concurrency race **PASSED** (1 winner, 19 conflicts resolved, 1 auto-promotion) |
| **Live AWS Cloud Deployment** | Optional via [`template.yaml`](template.yaml) (API Gateway + Lambda + DynamoDB + CloudWatch) — not yet deployed to an AWS cloud account |

> **Prototype notice:** All four Indian venues (`Shivajinagar Pension & Seva Kendra — Pune`, `Lajpat Nagar Community Assistance Hall — New Delhi`, `Gomti Nagar Municipal Service Room — Lucknow`, `Hall Gate Public Library Waiting Annexe — Amritsar`) are **fictional demonstration data**. No names, phone numbers, Aadhaar, addresses, or medical records are collected. WarmWindow is not a live government or emergency service.

---

## Real Interface Screenshots

Captured directly from headless Google Chrome running the built React + FastAPI app at `http://127.0.0.1:8000`:

| Desktop View (`1440×2100`) | Tablet View (`768×1024`) |
| --- | --- |
| ![WarmWindow 2.0 Desktop Interface](docs/screenshots/desktop-full.png) | ![WarmWindow 2.0 Tablet Interface](docs/screenshots/tablet-home.png) |

---

## What Makes WarmWindow Different

1. **Cold-exposure-aware arrival recommendations:** Scores every candidate 15-minute window using compatible seat availability, indoor occupancy pressure, waiting-list demand, configurable walking/travel buffer, venue winter mode (`Normal` / `Winter Watch` / `Cold Wave +5 min`), and optional live **Open-Meteo** weather data — returning a transparent plain-language explanation.
2. **Accessibility-first protected seating:** Tracks `standard`, `accessible`, and `companion` seats separately. Standard reservations **never** consume protected accessible capacity. Visitors never disclose a medical condition. Accessible + companion pairs allocate atomically.
3. **Fair, deterministic FIFO waitlist promotion:** Releasing, completing, expiring, or marking a booking as no-show automatically reconsiders waiting requests in FIFO order within compatible categories. A blocked earlier request never stalls a later compatible request.
4. **Concurrency-safe Boto3 reservation engine:** Every state mutation runs an atomic read-modify-conditional-write (`attribute_not_exists(pk)` or `#v = :v`) with bounded exponential backoff + full jitter on `ConditionalCheckFailedException`.
5. **Interactive Judge Sandbox & Real Race Lab:** Each judge gets an isolated session partition key (`SESSION#<sid>#VENUE#<vid>`). Walk through the 3-step last-seat & promotion story, then fire **2–10 real simultaneous Python threads** synchronized on a `threading.Barrier` to verify the single-winner invariant live.
6. **Inclusive civic UX:** English, हिन्दी (Hindi), and मराठी (Marathi) essential visitor UI, **Large text / senior-friendly mode**, keyboard navigation, ARIA live announcements, QR-coded anonymous passes, downloadable SVG tickets, printable coordinator sheets, and caregiver-assisted booking.

---

## Try the Demo in 30 Seconds

1. Start the app locally (see below) and open `http://127.0.0.1:8000`.
2. Click **Try Demo** in the top navigation.
3. **Step 1:** Click **Reserve 10:15** — takes the final accessible seat.
4. **Step 2:** Click **Send 2nd request** — enters the waitlist (or spills to a later window) instead of overbooking.
5. **Step 3:** Click **Release & promote** — cancels the first pass and promotes the waiting request automatically.
6. **Step 4 (Race Lab):** Pick **6 or 10 concurrent threads** and click **Fire simultaneous requests** — inspect real DB versions, `ConditionalCheckFailedException` conflict counts, and retries.

---

## Architecture & Meaningful AWS Usage

```mermaid
flowchart LR
  U[Browser: React + TypeScript] --> API[FastAPI Backend / Lambda Handler]
  API --> E[Allocation & Recommendation Engine]
  E --> SDK[Boto3 / Botocore Client]
  SDK -->|DATABASE_MODE=dynamodb| DDB[(Amazon DynamoDB Cloud)]
  SDK -->|DATABASE_MODE=dynamodb_local| LOCAL[(Official AWS DynamoDB Local JAR)]
  SDK -->|DATABASE_MODE=local_adapter| SQL[(Custom Local SQLite Adapter)]
  API -. optional live weather .-> OM[Open-Meteo API]
  SAM[AWS SAM template.yaml] -. optional cloud deploy .-> DDB
  SAM -.-> APIGW[API Gateway HTTP API + Lambda + CloudWatch]
```

### DynamoDB Data Model

| Record Type | Partition Key (`pk`) | Sort Key (`sk`) | Purpose |
| --- | --- | --- | --- |
| Venue Queue State | `SESSION#<session_id>#VENUE#<venue_id>` | `DATE#<YYYY-MM-DD>` | Versioned state (`version`, `payload`, `updated_at`) for atomic CAS |
| Audit Event | `SESSION#<session_id>#VENUE#<venue_id>` | `EVENT#<ISO-UTC>#<version>` | Append-only audit trail queried via `KeyConditionExpression` (`begins_with(sk, "EVENT#")`) |

### Concurrency Control (Optimistic Locking)

1. Read state consistently (`ConsistentRead=True`) and note version `v`.
2. Run pure allocation / transition logic in memory.
3. Write `v + 1` with `ConditionExpression`:
   - `attribute_not_exists(pk)` when `v == 0`
   - `#v = :v` when `v > 0`
4. On `ConditionalCheckFailedException`, increment conflict metrics, sleep with **bounded exponential backoff + full jitter**, and retry up to 16 times (20 in Race Lab).

### Reservation State Machine

```mermaid
stateDiagram-v2
  [*] --> confirmed: seat compatible
  [*] --> waiting: compatible windows full
  waiting --> confirmed: auto-promoted on release
  waiting --> cancelled
  waiting --> expired
  confirmed --> checked_in
  confirmed --> cancelled
  confirmed --> expired
  confirmed --> no_show
  checked_in --> completed
  checked_in --> cancelled
```

---

## Technology Stack

- **Frontend:** React 18, TypeScript, Vite, Lucide React icons, `qrcode` (MIT), custom WCAG-conscious CSS design system (no heavy UI bloat).
- **Backend:** Python 3.12+/3.13, FastAPI, Pydantic v2, Uvicorn, Mangum (AWS Lambda adapter), `httpx`, `python-dotenv`.
- **AWS SDK & Tooling:** `boto3`, `botocore` (Apache-2.0), official **AWS DynamoDB Local 3.3.2** (verified locally), **AWS SAM** (`template.yaml` ready for API Gateway + Lambda + DynamoDB + CloudWatch).
- **Weather:** Open-Meteo (CC BY 4.0) with coarse city coordinates, 4s timeout, 15-min TTL cache, and honest offline fallback.
- **Testing & CI:** `pytest`, FastAPI `TestClient`, multi-threaded `ThreadPoolExecutor` + `threading.Barrier` race tests, GitHub Actions CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

---

## Run Locally (Zero AWS Account Required)

```sh
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
python run.py
```

Open **http://127.0.0.1:8000** (API docs at `http://127.0.0.1:8000/api/docs`).

### Run Against Official AWS DynamoDB Local (Optional, No Cloud Cost)

With Java 17+ installed and DynamoDB Local extracted to `.dynamodb-local/`:

```sh
java -Djava.library.path=.dynamodb-local/DynamoDBLocal_lib -jar .dynamodb-local/DynamoDBLocal.jar -inMemory -sharedDb -port 8001
# In a second terminal:
DATABASE_MODE=dynamodb_local DYNAMODB_ENDPOINT_URL=http://127.0.0.1:8001 python run.py
```

### Run Automated Tests

```sh
python -m pytest -v
```

Latest verified run: **17 passed, 0 failed** in 2.67s (`tests/test_warmwindow.py`), plus **10-thread concurrency verification PASSED on official AWS DynamoDB Local 3.3.2** (`1` winner, `19` conditional conflicts resolved, `1` auto-promotion, `11` audit rows queried). See [`docs/hackathon/test-results.md`](docs/hackathon/test-results.md).

---

## Environment Configuration

Copy [`.env.example`](.env.example) to `.env`. Never commit secrets or AWS keys.

| Variable | Description |
| --- | --- |
| `APP_ENV` | `development` or `production` |
| `PORT` | Server port (Render sets this automatically) |
| `DATABASE_MODE` | `auto`, `dynamodb`, `dynamodb_local`, or `local_adapter` |
| `AWS_REGION` | AWS region (default `ap-south-1`) |
| `DYNAMODB_TABLE_NAME` | Target DynamoDB table name |
| `DYNAMODB_ENDPOINT_URL` | Endpoint for DynamoDB Local |
| `SESSION_SECRET` | Random secret for HMAC-signed visitor & coordinator tokens |
| `COORDINATOR_ACCESS_CODE` | Optional passcode for non-demo global coordinator mode |
| `DEMO_MODE` | `true` enables isolated judge demo sandbox & Race Lab |
| `WEATHER_ENABLED` | `true` enables optional Open-Meteo lookups |

---

## Render Deployment

[`render.yaml`](render.yaml) configures a single free-tier Python web service that installs backend packages, builds the React SPA, binds to `0.0.0.0:$PORT`, and serves `/api/health` for health checks.

> **Note:** Render's free tier spins down after inactivity (cold start ~30–50s). When live AWS DynamoDB credentials are not configured in Render, the app falls back to ephemeral local SQLite storage and shows a clear warning banner.

---

## Optional Real AWS Cloud Deployment (SAM)

```sh
sam validate --lint
sam build
sam deploy --guided   # choose ap-south-1 and review IAM permissions
```

Delete stack resources after judging to avoid ongoing charges: `sam delete --stack-name YOUR_STACK --region ap-south-1`. Billing alerts are **not** hard spending caps.

---

## Accessibility, Security & Privacy

- **WCAG 2.2 AA practices:** Semantic landmarks, skip link, visible focus rings, keyboard-friendly controls, `aria-live` announcements, non-colour-only status badges (icon + text), reduced-motion respect, responsive mobile/tablet/desktop layout, and **Large text mode**.
- **Security:** Server-side Pydantic validation, HMAC-signed visitor ownership & role-scoped coordinator tokens, SHA-256 hashed manage keys, idempotency keys, sliding-window rate limiting, CSP & security headers, payload caps (16 KB).
- **Privacy:** Zero PII collected. No names, phones, emails, Aadhaar, addresses, or medical details.

---

## Known Limitations

- All venues and capacities are fictional; reservations hold indoor *waiting seats*, not government service appointments.
- Single-item versioned queue state is partitioned by session/venue/date; a very high-volume live centre should shard by time window or use `TransactWriteItems`.
- No real SMS/WhatsApp reminders, no real live venue check-in hardware, no production identity provider.
- Live AWS cloud deployment (Lambda / API Gateway / DynamoDB cloud) has not yet been performed because no valid AWS cloud credentials were present in the build workspace.

---

## AI Assistance Disclosure & Credits

- **Solo Participant:** Anmol Patil (B.Tech CSE, graduating May 2027) — concept, project direction, hackathon registration, AWS Builder Center verification, review, video recording, and submission.
- **AI Assistance:** OpenAI ChatGPT assisted with the initial v1 prototype; Google Antigravity (Gemini) assisted with the WarmWindow 2.0 full-stack refactor (FastAPI, React/TypeScript UI, DynamoDB Local verification, tests, documentation, and submission materials). See [`docs/hackathon/ai-disclosure.md`](docs/hackathon/ai-disclosure.md).
- **Third-Party Credits:** [Boto3 / Botocore](https://github.com/boto/boto3) (Apache-2.0), [AWS DynamoDB Local](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.html), [FastAPI](https://fastapi.tiangolo.com/) (MIT), [React](https://react.dev/) (MIT), [Lucide Icons](https://lucide.dev/) (ISC), [`qrcode`](https://github.com/soldair/node-qrcode) (MIT), [Open-Meteo](https://open-meteo.com/) (CC BY 4.0).
- **Independence:** Completely independent student project. No Swiggy or Brandkrit Technologies code, data, or credentials are used.
- **License:** MIT License (see [`LICENSE`](LICENSE)).
