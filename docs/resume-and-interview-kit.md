# Resume, Portfolio & Amazon Interview Prep Kit

> Only claim skills, metrics, and deployments you have personally verified and can defend clearly in an interview.

---

## 1. ATS-Friendly Resume Entry

**WarmWindow — Winter-Aware Indoor Waiting Coordination Platform** | *Python, FastAPI, React, TypeScript, Boto3, Amazon DynamoDB Local*
- Engineered a full-stack indoor waiting coordination prototype across 4 fictional winter venues, eliminating double-booking of protected accessible/companion seating via **Boto3 optimistic concurrency control** (`GetItem` consistent reads + conditional `PutItem` with exponential backoff and full jitter).
- Verified the reservation engine against **official AWS DynamoDB Local 3.3.2** using a 10-thread barrier-synchronized race test (`1` winner, `19` `ConditionalCheckFailedException` conflicts recovered, `1` FIFO auto-promotion on release, `11` partitioned `EVENT#` audit items queried).
- Built an explainable arrival-window recommender integrating live **Open-Meteo** weather, occupancy pressure, and venue Cold Wave buffers, paired with an accessible React/TypeScript UI (English/Hindi/Marathi, large-text mode, QR passes, role-protected coordinator console).
- Authored 17 automated `pytest` unit/integration/security tests, GitHub Actions CI, a Render deployment blueprint, and an AWS SAM template (`API Gateway`, `Lambda`, `DynamoDB`, `CloudWatch`). *(Solo hackathon project; AI-assisted development disclosed in README.)*

---

## 2. Short Descriptions

- **GitHub Repository Description:**
  `Winter-aware, accessibility-first indoor waiting coordination platform built with FastAPI, React/TS, Boto3, and DynamoDB conditional writes — AWS Winter Hacks 2026.`
- **GitHub Topics:**
  `aws`, `winter-hacks`, `wemakedevs`, `accessibility`, `full-stack`, `dynamodb`, `boto3`, `fastapi`, `react`, `typescript`, `reservation-system`, `social-impact`, `serverless`
- **LinkedIn Project Description:**
  Built **WarmWindow — A warmer way to wait** as a solo entry for AWS Winter Hacks 2026 (WeMakeDevs × AWS Builder Center). WarmWindow helps elderly visitors and caregivers avoid standing outside in winter queues by coordinating staggered 15-minute indoor waiting windows with protected accessible seating, fair FIFO waitlist promotion, live Open-Meteo winter context, EN/HI/MR support, and concurrency-safe Boto3 conditional writes verified on official AWS DynamoDB Local 3.3.2. Includes an interactive Judge Race Lab that fires 10 simultaneous threads at the last seat. *(AI-assisted development disclosed openly in the repo.)*
- **Peerlist Launch Summary:**
  Nobody should have to stand in the cold just to get their turn. WarmWindow coordinates indoor waiting rooms with protected accessible seats, explainable arrival recommendations, QR passes, and real optimistic-locking concurrency control via Boto3 & DynamoDB Local. Try the 10-thread last-seat race right inside the app!

---

## 3. Concise Technical Pitch (60 Seconds for Amazon Interviews)

"WarmWindow solves a concrete winter crowding problem: keeping visitors out of cold outdoor queues when indoor waiting rooms have limited seats. The hardest technical problem was preventing overbooking on the final accessible seat under concurrent requests without locking the whole database. I modelled each `(session, venue, date)` queue state as a versioned item in DynamoDB with a composite key (`pk`, `sk`), read with `ConsistentRead=True`, ran deterministic allocation logic in memory, and wrote back using conditional `PutItem` (`#v = :v`). When threads race, DynamoDB rejects stale writers with `ConditionalCheckFailedException`; my store retries with bounded exponential backoff and full jitter. I verified that invariant with 10 synchronized threads on official AWS DynamoDB Local 3.3.2 — exactly 1 winner, 19 conflicts cleanly recovered, and automatic FIFO promotion when the winner cancelled."

---

## 4. Ten Likely Interview Questions & Straightforward Answers

1. **How do the frontend and backend communicate?**
   React/TypeScript calls REST JSON endpoints under `/api/*` with `X-Session-Id` for isolated demo workspaces and `X-Coordinator-Token` (HMAC-signed) for privileged coordinator routes. In production/Render, FastAPI serves the built SPA from `frontend/dist` so everything runs cleanly from one origin.
2. **What is optimistic concurrency control (optimistic locking)?**
   Instead of acquiring a blocking lock before reading, each request reads item version `v`, computes the new state locally, and writes `v + 1` *only if* the stored version is still `v`. If another writer won the race, the write fails conditionally and the caller retries on fresh state.
3. **Why can't two simultaneous reservations both win the last accessible seat?**
   Because both read `v`, try `PutItem` with `ConditionExpression="#v = :v"`, and DynamoDB executes conditional checks atomically per item. Exactly one write advances the version to `v + 1`; the second fails with `ConditionalCheckFailedException`, reloads `v + 1` (seeing 0 accessible seats left), and cleanly joins the waitlist or next window.
4. **Why add exponential backoff AND full jitter?**
   If 10 threads fail simultaneously and retry after the exact same fixed delay, they collide again ("retry storm"). Increasing the max wait exponentially and picking a random value in `[2ms, base_delay]` spreads retries out so threads converge quickly.
5. **How does the allocation & fairness algorithm protect accessible seats?**
   `standard`, `accessible`, and `companion` capacities are tracked in separate counters inside each slot. `can_fit()` only inspects the compatible pool, so standard bookings never touch protected accessible seats. On release/expiry/no-show, `_promote_waitlist()` scans waiting requests in FIFO order, promotes the oldest compatible one, and skips incompatible requests without blocking later compatible visitors.
6. **How do you prevent duplicate bookings if a user double-clicks or retries on flaky mobile data?**
   The client generates an `idempotency_key` per submit attempt. Inside the atomic state mutation, `reserve()` checks `state["idempotency"]` before creating a booking and returns the original reservation if the key was already processed.
7. **What are the scaling limits of a single versioned item per venue-day?**
   Two limits: write contention when thousands of visitors hit the same venue simultaneously, and DynamoDB's 400 KB max item size. In production, I would shard bookings by `(venue, date, slot)` or separate booking items using `TransactWriteItems` across a seat-counter item and the booking item, plus DynamoDB TTL to purge old demo partitions.
8. **How do you secure visitor and coordinator operations?**
   References are unguessable (`WW-` + 8 unambiguous chars), paired with a random manage key stored only as a SHA-256 hash and an HMAC-signed capability token. Coordinator endpoints verify a server-side HMAC role token scoped either strictly to the isolated demo session or to a configured passcode.
9. **What happens if Open-Meteo weather or the database is temporarily unavailable?**
   Weather lookups have a 4-second timeout and 15-minute TTL cache; failures return an honest `available: false` fallback so core booking never breaks. Non-conflict storage errors (like throttling) propagate cleanly to FastAPI and return safe error responses without leaking stack traces.
10. **How did you verify AI-generated code and make sure it actually works?**
    I kept tests strictly real (no mocked concurrency outcomes): 17 `pytest` tests covering invariants, security boundaries, and failure paths, plus a live 10-thread barrier race against official AWS DynamoDB Local 3.3.2 — which even surfaced a real credential-formatting bug (`local-dev-key` rejected by DynamoDB Local 3.3.2) that I fixed and re-verified.
