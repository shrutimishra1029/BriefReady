# BriefReady

**Turning vague client messages and chat threads into verified, sign-off-ready project briefs without guessing.**

Built by **Team StackUp** (Shruti Mishra — Solo Participant, TSEC Mumbai) for the **TryHackingMe Hackathon (Final Round — Top 50)**.

- **Live Demo:** https://trybriefready.vercel.app
- **Backend API Health:** https://briefready-api-9i8e.onrender.com/api/health

## What BriefReady Does

Freelancers receive messy, contradictory project requests over WhatsApp, Instagram, and email. BriefReady audits them deterministically before you quote or kick off:

1. **Single Messages & Multi-Message Thread Ingestion:** Paste a single message, paste a WhatsApp/timestamped chat thread (`[10:12 AM] Client: ...`), or build a thread step-by-step in **Thread Builder**. Every character of the original text is preserved verbatim in the sticky left pane.
2. **Contradiction & Conflict Detection Engine (Round 3):** Automatically catches 6 classes of scope creep and contradictions across messages (1-page scope vs. multi-module features like blog/login/checkout, conflicting page/deliverable counts, shifting deadlines, mutually exclusive budgets, content ownership clashes, and conflicting revision limits). Cites **both** verbatim quotes side-by-side, highlights both spans simultaneously when clicked, blocks quoting readiness, and puts reconciliation questions at the top of the blocker list.
3. **7 Fixed Decision Slots + 4 Deterministic Code Rules (AI cannot override):**
   - **Quote rule:** Normalizes spacing, curly quotes, dashes, and case with a 1:1 character index map + >=86% token-window fuzzy snap. Hallucinated quotes are blocked and logged.
   - **Vague-word rule:** 140+ English + Hinglish / regional vague terms (`modern`, `quickly`, `ASAP`, `jaldi`, `sasta`, `tagda`, `bindaas`, `adjust kar lenge`, `dekh lenge`, etc.) force that claim to **Unclear**.
   - **Value rule:** Concrete date/duration (`dateparser`), count, budget, and revision verification.
   - **Blank rule:** Draft brief & checklist are built purely by code from **Confirmed** items only; unverified gaps render as `"To be confirmed"`.
4. **Stage-2 Client Reply Re-Ingestion, Provenance & Brief Diff (Round 3):** Paste the client's follow-up reply to re-run all 4 code rules + Conflict Detector, automatically close resolved gaps with **Verified: Client Reply** badges, preserve freelancer overrides as **User-Edited**, and inspect a visual **Before -> After Brief Diff**.
5. **Project-Type Audit Profiles, Dual-Tone Questions, Sign-Off Exports & Live 20-Case Benchmark (Round 3):**
   - Selectable discipline profiles (**Auto**, **Web / App**, **Branding / Design**, **Video / Reels**, **Copywriting**) with domain-specific blocker checks and one-click profile suggestion.
   - **Casual (WhatsApp)** vs. **Formal (Email)** tone toggle for prioritised follow-up questions (max 6).
   - Instant **Markdown (`.md`)** download and backend-generated **Client Sign-Off PDF (`.pdf`)** preserving quote evidence, provenance tags, and signature blocks.
   - In-app **Live 20-Case Benchmark Harness** (`GET /api/benchmark`) running 20 real-world messy scenarios live inside the UI.

## Tech Stack

- **Frontend:** React 19 + Vite 6 + Plain CSS (`frontend/`) — localStorage auto-save, native `<dialog>` benchmark modal, mobile-responsive layout
- **Backend:** Python + FastAPI + Pydantic v2 + `dateparser` + `httpx` + `reportlab` (`backend/`)
- **Testing:** `pytest` with **26/26 automated tests passing** (`test_10_messy_requests.py`, `test_api.py`, `test_round3_features.py`) + **20/20 live benchmark harness**
- **Deployment:** Vercel (frontend) + Render (backend)

## Local Setup

### 1. Clone & Start the Backend (FastAPI)

```bash
git clone https://github.com/shrutimishra1029/BriefReady.git
cd BriefReady/backend
python -m venv .venv
# Windows:
.venv\Scripts\pip install -r requirements.txt
# macOS/Linux:
# .venv/bin/pip install -r requirements.txt

# Optional: copy .env.example to .env and add GROQ_API_KEY (recommended, free tier: openai/gpt-oss-120b)
# or GEMINI_API_KEY / OPENAI_API_KEY / OPENROUTER_API_KEY.
# Without an API key, BriefReady runs in Limited Offline Mode automatically.

.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

### 2. Run the Full Automated Test Suite

```bash
cd backend
.venv\Scripts\pytest -v
```

### 3. Start the Frontend (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api/*` to `http://127.0.0.1:8000`.

## Product Roadmap

- **Near-Term:** Chrome Extension for WhatsApp Web & Gmail (1-click audit inside chats), shareable client approval links with timestamped sign-off, and expanded regional vague-word packs.
- **Mid-Term:** Optional encrypted Project History Vault (preserving zero-signup guest mode), custom agency audit profiles, and mid-project scope-change delta alerts.
- **Scale:** 1-click checklist sync to Notion/Linear/Trello/Jira, scope-anchored estimate helpers, and Redis-backed multi-worker infrastructure for studios.
