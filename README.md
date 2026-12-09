# BriefReady

**Turning a vague client message into a verified project brief without guessing.**

Built by **Team StackUp** (Shruti Mishra — Solo Participant, TSEC Mumbai).

- **Live Demo:** https://brief-ready-gules.vercel.app
- **Backend API Health:** https://briefready-api-9i8e.onrender.com/api/health

## What BriefReady Does

Freelancers receive messy project requests over WhatsApp, Instagram, and email. BriefReady sits between receiving that message and replying to the client:

1. **Original text always visible:** Paste a message and view it unchanged on the left with green (`Confirmed`) and amber (`Unclear`) quote highlights.
2. **7 Fixed Decision Slots:** Audits every request against 7 fixed slots (*Project goal & type, Deliverables & scope, Features & specifications, Dates & deadlines, Responsibilities, Constraints & budget, Definition of done*) so silence is caught explicitly as **Missing**.
3. **4 Deterministic Code Rules (AI cannot override):**
   - **Quote rule:** Every Confirmed/Unclear item must map to an exact verified quote in the original text (with normalization + high-threshold fuzzy snap back to exact character offsets). Hallucinated quotes are dropped before reaching the UI.
   - **Vague-word rule:** English + Hinglish vague terms (`modern`, `simple`, `quickly`, `ASAP`, `affordable`, `jaldi`, `sasta`, `baad mein`, `dekh lenge`, etc.) force that claim to **Unclear** per claim.
   - **Value rule:** Dates, durations, counts, budgets, and revision limits must carry concrete values (verified with `dateparser` and pattern checks).
   - **Blank rule:** The editable brief and deliverables checklist are built purely by code from **Confirmed** items only; gaps render as `"To be confirmed"`.
4. **Code-Computed Readiness & Prioritised Questions:** Shows exact counts (`Confirmed / Unclear / Missing`), a deterministic readiness badge (`Not ready to quote` / `Needs clarification` / `Ready for kickoff`), and up to 6 prioritised follow-up questions (blockers first) with one-click Copy buttons.
5. **Honest Limited Offline Mode:** Works with zero API keys or when an AI service is unavailable, clearly informing the user on-screen while still verifying vague words, dates/counts/budgets, quotes, and missing slots.

## Tech Stack

- **Frontend:** React 19 + Vite 6 + Plain CSS (`frontend/`)
- **Backend:** Python + FastAPI + Pydantic v2 + `dateparser` + `httpx` (`backend/`)
- **Testing:** `pytest` with a 10-messy-request benchmark suite + FastAPI API tests (`backend/tests/`)
- **Deployment:** Vercel (frontend) + Render (backend)

## Local Setup

### 1. Backend (FastAPI)

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\pip install -r requirements.txt
# macOS/Linux:
# .venv/bin/pip install -r requirements.txt

# Optional: copy .env.example to .env and add GEMINI_API_KEY / OPENAI_API_KEY / GROQ_API_KEY
# Without an API key, BriefReady runs in Limited Offline Mode automatically.

.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

### 2. Run the 10-Messy-Request Test Suite

```bash
cd backend
.venv\Scripts\pytest -v
```

### 3. Frontend (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api/*` to `http://127.0.0.1:8000`.

## Deploying (Render + Vercel)

1. **Backend on Render:** Connect your GitHub repo to Render using the root `render.yaml` Blueprint (or create a Python Web Service with root directory `backend`, build `pip install -r requirements.txt`, start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`). Set `ALLOWED_ORIGINS` to your deployed Vercel URL (e.g. `https://<your-app>.vercel.app`) and optionally add `GEMINI_API_KEY` (or `GROQ_API_KEY` / `OPENAI_API_KEY`) in Render Environment Variables.
2. **Frontend on Vercel:** Import the GitHub repo in Vercel, set **Root Directory** to `frontend`, and add environment variable `VITE_API_BASE_URL=https://<your-render-service>.onrender.com`.
