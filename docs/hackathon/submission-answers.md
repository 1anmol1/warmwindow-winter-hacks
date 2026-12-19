# AWS Winter Hacks 2026 — Submission Form Answers (Draft for Review)

> Review every line carefully before submitting. Replace the YouTube URL and Render URL only with real verified URLs. Never submit unverified claims.

---

## Project title (required)

**WarmWindow — A Warmer Way to Wait**

## GitHub link (required)

`https://github.com/1anmol1/warmwindow-winter-hacks`

## Deployed project link

*Pending Render deployment — add the verified URL after completing `render login` + blueprint deploy.*
*(Expected pattern: `https://warmwindow-winter-hacks.onrender.com` — DO NOT submit until actually deployed and verified.)*

## YouTube video demonstration link (required)

*Pending upload — record a ≤ 3:00 video using [`demo-video-script.md`](demo-video-script.md), upload as Public or Unlisted, verify in a signed-out browser, then paste here.*

---

## What does your project do? (required)

WarmWindow starts from a quiet, everyday winter problem: on cold mornings in India, people visiting pension offices, municipal service centres, community halls, or public libraries often arrive early and stand outside because indoor waiting rooms only hold a handful of seats. For elderly visitors, people with mobility limitations, and caregivers, waiting outside in winter air or fog is unnecessarily uncomfortable.

WarmWindow is a winter-aware, accessibility-first indoor waiting coordination platform. Instead of turning everyone into a walk-in crowd at opening time, it coordinates limited indoor seating across staggered 15-minute arrival windows (IST). A visitor picks one of four fictional demonstration centres, sets their earliest arrival time and walking/travel buffer, chooses standard, accessible, or companion seating, and immediately receives an explainable window recommendation plus an anonymous QR-coded pass (`WW-XXXXXXXX`). No names, phone numbers, Aadhaar, addresses, or medical records are ever asked.

What makes WarmWindow different from an ordinary booking form:
- **Cold-exposure-aware recommendations:** Scores candidate windows using compatible seat availability, indoor occupancy pressure, waiting-list demand, venue winter mode (`Normal`, `Winter Watch`, or `Cold Wave` with an extra 5-minute buffer), and live coarse city weather from Open-Meteo (with honest fallback when unavailable).
- **Protected accessible seating:** Standard reservations can never consume protected accessible capacity. Visitors do not need to disclose a medical condition, and accessible + companion seats allocate atomically.
- **Fair FIFO waitlist promotion:** Releasing, completing, expiring, or marking a seat as no-show automatically reconsiders waiting requests in FIFO order within compatible categories — and a blocked earlier request never holds back a later compatible request.
- **Concurrency-safe reservation engine:** Every mutation uses optimistic concurrency control via Boto3 conditional `PutItem` (`attribute_not_exists(pk)` or `#v = :v`) with bounded exponential backoff and full jitter.
- **Judge Demo Sandbox & Real Race Lab:** Each judge gets an isolated session partition key to step through the last-seat & promotion story, then fire 2–10 real simultaneous threads against Boto3 conditional writes to inspect actual DB versions, `ConditionalCheckFailedException` conflict counts, and retries.
- **Inclusive experience:** Essential visitor flows work in English, हिन्दी (Hindi), and मराठी (Marathi), with a one-click Large text / senior-friendly mode, downloadable SVG tickets, caregiver-assisted booking, and a role-protected coordinator console.

Limitations: WarmWindow is a hackathon prototype with fictional venue data. A waiting-seat pass is not a guaranteed government counter appointment, and live AWS cloud deployment (Lambda / API Gateway / DynamoDB cloud) has not yet been performed.

---

## How did you use AWS in your project? (required)

### Variant A — Local Boto3 + Official AWS DynamoDB Local (Current Verified State)

WarmWindow uses **two AWS open-source/local technologies** directly in its working persistence engine:

1. **AWS SDK for Python (`boto3` / `botocore`, Apache-2.0):** All state reads, reservations, cancellations, reschedules, check-ins, capacity updates, and waitlist promotions go through real Boto3 DynamoDB client calls (`CreateTable`, `DescribeTable`, `GetItem`, conditional `PutItem`, and `Query`). Every write enforces optimistic concurrency control using `ConditionExpression` (`attribute_not_exists(pk)` for version 0 and `#v = :v` for subsequent versions). When concurrent requests collide, Boto3 raises `ClientError` (`ConditionalCheckFailedException`), and WarmWindow reloads fresh state and retries with bounded exponential backoff and full jitter (up to 16 retries, 20 in the Race Lab).
2. **Official AWS DynamoDB Local (`DynamoDBLocal.jar` v3.3.2):** We downloaded and verified the entire Boto3 engine against AWS's official DynamoDB Local runtime (Java 17, in-memory mode). In a 10-thread barrier-synchronized race test for the single remaining accessible seat at `10:15 IST`, DynamoDB Local rejected stale writers cleanly, WarmWindow recovered **19 real `ConditionalCheckFailedException` conflicts**, assigned **exactly 1 winner** to `10:15 IST` (4 later-slot overflow, 5 waitlisted, 10 unique references), queried 11 append-only `EVENT#` audit items from the same partition key, and auto-promoted 1 waiting visitor when the winner cancelled.

For zero-setup local development and CI, the project also includes a clearly labelled custom SQLite-backed DynamoDB protocol adapter (`local_adapter` mode). It is explicitly tagged `(NOT AWS Cloud)` in the UI and documentation so it is never confused with Amazon DynamoDB itself. An **AWS SAM template (`template.yaml`)** defines an optional API Gateway HTTP API + Lambda (`Mangum`) + composite-key DynamoDB + CloudWatch Logs deployment, which has not yet been deployed to a live AWS cloud account.

### Variant B — Only If You Deploy Live AWS Cloud Before Submitting

*(Replace Variant A only after actually deploying `template.yaml` or attaching a live DynamoDB table and verifying end-to-end.)*

---

## Team leader's contributions (required — edit to match reality)

I am the solo participant (Anmol Patil, final-year B.Tech Computer Science and Engineering student graduating in May 2027). I defined the winter problem statement, product direction, accessibility priorities, and hackathon submission plan, and used AI coding tools (OpenAI ChatGPT for the initial v1 prototype and Google Antigravity / Gemini for the WarmWindow 2.0 refactor, UI redesign, test expansion, DynamoDB Local verification, and documentation drafts).

*(Before submitting, personally update this paragraph with the exact steps you completed yourself: e.g., running the app locally, testing the Reserve / My Pass / Try Demo / Coordinator flows, reviewing the Boto3 optimistic concurrency code, deploying to Render, recording the demo video, and verifying the final submission.)*

---

## Feedback: What did you dislike about the AWS services you used? (required)

While testing Boto3 against official **AWS DynamoDB Local 3.3.2**, we hit an unexpected `UnrecognizedClientException: The Access Key ID or security token is invalid` error on `DescribeTable` because our dummy local access key (`local-dev-key`) contained hyphens. Switching to alphanumeric dummy credentials (`fakeMyKeyId` / `fakeSecretAccessKey`) fixed it immediately. The error message did not hint that the key format or hyphen was the issue in local mode, which costs beginners debugging time.

Second, DynamoDB's low-level client typed attribute format (`{"S": ...}`, `{"N": ...}`) and `ConditionExpression` / `ExpressionAttributeNames` syntax (especially for reserved words like `version`) require careful boilerplate before a first working optimistic-locking loop. An official, tiny, runnable beginner recipe showing `GetItem` → conditional `PutItem` → `ConditionalCheckFailedException` retry with jitter, tested against DynamoDB Local 3.x, would make the developer experience much smoother.

*(Note: Live AWS cloud services were not deployed yet in this build, so no live cloud billing/IAM onboarding feedback is claimed.)*

---

## Feedback: What did you like about the AWS services you used? (required)

Two concrete things worked really well:
1. **Clean endpoint parity via Boto3:** Setting `endpoint_url` on `boto3.client("dynamodb")` lets the exact same persistence class (`app/store.py`) target Amazon DynamoDB cloud, official AWS DynamoDB Local 3.3.2, and our zero-setup local adapter without changing a single line of booking or concurrency logic.
2. **Storage-layer correctness via conditional `PutItem`:** Expressing `#v = :v` directly in DynamoDB's conditional write API guarantees mutual exclusion on the final accessible seat even when 10 parallel threads hit the exact same window simultaneously. Combined with `botocore`'s structured `ClientError` codes (`ConditionalCheckFailedException`), our app cleanly separates recoverable race contention from genuine storage failures (`ProvisionedThroughputExceededException`, network errors) and exposes real conflict/retry counts in the UI.
