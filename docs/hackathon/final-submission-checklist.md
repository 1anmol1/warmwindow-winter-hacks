# Final Submission Checklist — AWS Winter Hacks 2026

Deadline: **December 20, 2026, midnight IST**

## Technical Readiness
- [x] Existing GitHub repo retrieved with full original Dec 19, 2026 commit history preserved
- [x] WarmWindow 2.0 backend refactored (FastAPI, Pydantic v2, HMAC auth, rate limits, security headers)
- [x] React 18 + TypeScript + Vite accessible frontend built (`0` TS errors, `0` npm vulnerabilities)
- [x] Multi-venue winter support + protected accessible/companion seating + Cold Wave mode
- [x] Live Open-Meteo weather integration with honest offline fallback
- [x] EN / हिन्दी / मराठी UI + Large text / senior-friendly mode + QR downloadable tickets
- [x] Isolated judge demo sandbox + real multi-threaded Concurrency Race Lab
- [x] `17 passed` in `pytest` suite (`tests/test_warmwindow.py`)
- [x] Verified against **official AWS DynamoDB Local 3.3.2** (10-thread race, 19 conflicts resolved, 1 auto-promotion)
- [x] Real desktop & tablet screenshots captured and embedded in `README.md`
- [x] `render.yaml`, `template.yaml`, `.env.example`, `.gitignore`, `LICENSE`, `.github/workflows/ci.yml` ready
- [ ] Run `render login` and deploy blueprint on Render *(personal action)*
- [ ] Optional: configure valid AWS credentials (`ap-south-1`) for live DynamoDB cloud *(personal action)*

## Contest Submission Steps (Personal Actions)
- [ ] Open `http://127.0.0.1:8000` (and live Render URL once deployed) and personally test Reserve, My Pass, Try Demo, Coordinator, and AWS & Design tabs
- [ ] Review `app/store.py` and `app/engine.py` so you can explain optimistic locking and waitlist promotion clearly
- [ ] Record ≤ 3:00 YouTube demo video following [`demo-video-script.md`](demo-video-script.md)
- [ ] Upload video as **Public** or **Unlisted** and verify it plays in an **incognito / signed-out** browser
- [ ] Review and personalize [`submission-answers.md`](submission-answers.md), especially Team Leader's Contributions and AWS Feedback
- [ ] Verify public GitHub repo + CI status + exact YouTube URL + exact Render URL (if deployed)
- [ ] Submit once on `https://www.wemakedevs.org/aws/winter/submit` before midnight IST on Dec 20, 2026
