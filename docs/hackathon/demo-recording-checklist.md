# Demo Recording Checklist

## Before Recording
- [ ] Run `.venv/bin/python -m pytest -v` and confirm `17 passed`.
- [ ] Start server cleanly (`python run.py` OR with official AWS DynamoDB Local 3.3.2 running on `:8001` so the top banner displays the green live AWS DynamoDB Local badge!).
- [ ] Open `http://127.0.0.1:8000` (or verified Render URL) in a fresh incognito browser window at `1440×900` (100% zoom).
- [ ] Close personal tabs, notifications, and hide any secrets/API keys.
- [ ] Click **Try Demo** → **Reset my demo session** once before recording so the scenario starts clean.
- [ ] Have `app/store.py` open in your editor on line 185 (`ConditionExpression`) for the 15-second code flash.

## During Recording (≤ 2:50!)
- [ ] Speak clearly at a calm pace; target `2:35–2:45`.
- [ ] Show the **New Delhi** venue weather strip (chilly winter weather!).
- [ ] Show **Large text mode** + **Hindi** toggle briefly.
- [ ] Show **Reserve** → accessible seat + companion → QR pass.
- [ ] Show **Try Demo** Steps 1, 2, 3 → **Race Lab (10 concurrent threads)** → real `INVARIANT PASSED`.
- [ ] Show **AWS & Design** tab + `app/store.py` conditional write expression.
- [ ] Show **Coordinator** → **Cold Wave** toggle + quick flash of `pytest` output.

## After Recording
- [ ] Verify total duration is strictly **under 3:00** (e.g. `2:42`).
- [ ] Upload to YouTube as **Public** or **Unlisted**.
- [ ] Open the YouTube link in a **signed-out / incognito browser** to confirm judges can watch it.
- [ ] Paste the exact YouTube URL into `docs/hackathon/submission-answers.md` and the official form.
