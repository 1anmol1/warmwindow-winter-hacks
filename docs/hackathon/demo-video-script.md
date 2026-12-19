# WarmWindow 2.0 — Demo Video Script (Target: 2:40)

> Mandatory rule: **≤ 3 minutes**, uploaded to YouTube as **Public** or **Unlisted**, tested in a signed-out browser.
> Only show real implemented features — never show fake animations or un-deployed cloud consoles.

- **Suggested YouTube Title:** `WarmWindow — A Warmer Way to Wait (AWS Winter Hacks 2026)`
- **Target Duration:** `2 minutes 40 seconds`
- **Thumbnail Concept:** Clean screenshot of the WarmWindow desktop hero (warm arched window artwork + "Save your place. Stay out of the cold.") with a bold high-contrast badge: `Boto3 + DynamoDB Local · 10-Thread Race`.

---

## Exact Timestamped Script & Screen Sequence

### 0:00–0:20 — The Human Problem
- **Screen:** Start on the WarmWindow landing page (`http://127.0.0.1:8000` or verified Render URL), showing the warm arched window hero.
- **Narration:**
  > "On cold winter mornings in India, people visiting pension offices, municipal centres, and community halls often stand outside because indoor waiting rooms only hold a few seats. Nobody should have to stand in the cold just to get their turn. That's why I built WarmWindow — a warmer way to wait."

### 0:20–0:40 — The Product & Accessibility
- **Screen:** Scroll gently past the live Open-Meteo weather strip (switch to **New Delhi** to show crisp chilly weather!) and the 4 fictional venues. Briefly toggle **Large text mode** and switch language to **हिन्दी** then back to **English**.
- **Narration:**
  > "WarmWindow coordinates limited indoor waiting seats across staggered 15-minute windows. Visitors pick a centre, see live coarse weather context from Open-Meteo, and can switch to Hindi, Marathi, or a large-text senior-friendly view. Zero personal or medical information is ever collected."

### 0:40–1:10 — Visitor Reservation & Smart Recommendation
- **Screen:** Back on **Shivajinagar Kendra (Pune)**, select **Accessible seat**, check **Also reserve a companion seat**, point out the amber **Recommended window** explanation box, click **Confirm indoor reservation**, and show the **QR-coded anonymous pass** + **Save manage key**.
- **Narration:**
  > "Standard reservations never consume protected accessible seating. Our explainable recommendation engine picks the calmest compatible window using capacity, travel buffer, winter mode, and weather context. Confirming generates an anonymous QR pass and a one-time manage key stored as a SHA-256 hash."

### 1:10–1:45 — Core Engineering Innovation (Last Seat + Race Lab)
- **Screen:** Click **Try Demo** tab. Click **Reserve 10:15**, then **Send 2nd request**, then **Release & promote**. Scroll to **Last-Seat Concurrency Race Lab**, select **10 concurrent threads**, and click **Fire 10 simultaneous requests**. Pause 2 seconds on the green **INVARIANT PASSED** banner and worker table.
- **Narration:**
  > "The hard engineering problem is the last seat. In this isolated judge sandbox, reserving 10:15 twice puts the second visitor on a fair FIFO waitlist — releasing the first promotes them automatically. Now let's fire 10 real simultaneous Python threads synchronized on a barrier at that exact same seat. Only one thread wins 10:15; every stale write hits a conditional conflict and retries with exponential backoff and jitter."

### 1:45–2:10 — AWS Architecture & Honest Tooling
- **Screen:** Click **AWS & Design** tab, then briefly show `app/store.py` lines with `ConditionExpression` and the terminal output from official **AWS DynamoDB Local 3.3.2** (or live DynamoDB console if deployed).
- **Narration:**
  > "All mutations go through AWS's Boto3 SDK using DynamoDB conditional PutItem (`attribute_not_exists(pk)` or `#v = :v`), partitioned by session, venue, and date, with append-only `EVENT#` audit queries. I verified this exact code against official AWS DynamoDB Local 3.3.2 — handling 19 conflicts cleanly across 10 threads. The repo also includes an AWS SAM template for API Gateway, Lambda, and DynamoDB."

### 2:10–2:28 — Coordinator Controls & Tests
- **Screen:** Click **Coordinator** tab → **Enter Demo Coordinator Mode** → click **Cold Wave (+5m buffer)** → briefly flash terminal showing `17 passed` in `pytest -v`.
- **Narration:**
  > "Coordinators get a role-protected console to activate Cold Wave mode, place seat holds, handle no-shows or expiries, and inspect audit logs. The backend passes 17 automated pytest tests covering state transitions, accessible protection, idempotency, security, and concurrency."

### 2:28–2:40 — Honest Wrap-up & Disclosure
- **Screen:** Return to the WarmWindow hero.
- **Narration:**
  > "WarmWindow is a solo prototype built with AI coding assistance, using fictional venue data. I'd love to explore piloting it with real community centres next. Thank you for watching — stay warm."

---

## Suggested YouTube Description

```text
WarmWindow — A Warmer Way to Wait (AWS Winter Hacks 2026 | WeMakeDevs × AWS Builder Center)

Nobody should have to stand in the cold just to get their turn.
WarmWindow is a winter-aware, accessibility-first indoor waiting coordination prototype using Boto3 optimistic concurrency control over the Amazon DynamoDB protocol (verified locally against official AWS DynamoDB Local 3.3.2).

GitHub: https://github.com/1anmol1/warmwindow-winter-hacks
Built by: Anmol Patil (Solo participant, B.Tech CSE 2027)
AI Assistance Disclosure: ChatGPT (initial v1) and Google Antigravity / Gemini (WarmWindow 2.0 refactor, UI, tests, docs). Disclosed in full inside the repository README and docs/hackathon/ai-disclosure.md.
Note: All venues and data are fictional demonstration records. No personal or medical data is collected.
```
