# Meeting Analyzer

Parallel, multilingual real-time meeting analyzer built with **Streamlit**, **`soundcard`**, **`faster-whisper`**, **SQLite (WAL mode)**, and **local `llama-swap` / `llama-server` / Ollama / Gemini** LLMs.

It captures live system loopback audio (Zoom, Google Meet, Microsoft Teams), microphone input, uploaded `.wav`/`.mp3`/`.txt` files, or simulated multilingual streams, auto-detects spoken languages, translates captions in real time, and selectively runs AI agents to extract facts, structured action items, rolling summaries, and calendar reminders.

---

## What Works

- **Authentication & Per-User Retrieval Preferences:** Sign Up / Sign In gate backed by SQLite `users` (`hashlib.scrypt` + 16-byte random salt) and `user_preferences`. Only the agents and streams you enable run in the backend loop.
- **Parallel Audio Capture (`soundcard` + `numpy`):** Captures rolling 4-second `16kHz` mono `float32` chunks from **System Loopback**, **Microphone**, or **Both in parallel**, alongside a **Simulated Live Multilingual Demo** mode.
- **Audio & Transcript File Upload (`.wav`, `.mp3`, `.txt`):** Upload `.wav` or `.mp3` audio recordings (decoded via `faster-whisper` / `PyAV`) or `.txt` transcripts from the sidebar to process them through the exact same transcription, translation, and selective analysis pipeline.
- **Multilingual Transcription & Translation (`faster-whisper`):** Auto-detects language per chunk (`language=None`, `vad_filter=True`) and produces live target-language comprehension translations (English, Hindi, Spanish, French, German, Japanese, Tamil, Mandarin).
- **Structured Action & Owner Agent (`backend/agents/actions.py`):**
  - Extracts strict JSON `{task, owner, due, place, priority, quote}` using `MEETING_DATE` (or today's date) to resolve ISO `YYYY-MM-DD` `due` dates.
  - Uses `null` (`None`) for unstated fields without guessing, rejects any item whose verbatim `quote` is not found in the transcript, and deduplicates repeated `(task, owner, due)` entries in SQLite.
- **Live Date / Time / Place Fact Picker (`backend/agents/facts.py`):** Picks up explicit dates (regex + `dateparser` relative to `meeting_date`), times, and simple rule-based places live (`DATE`, `TIME`, `PLACE` badges) alongside LLM-extracted facts and decisions.
- **Rolling Summary & Error Visibility:** Maintains a concise rolling summary (`backend/agents/summary.py`), logs LLM/timeout/bad-JSON errors with Python `logging`, and surfaces them in the Streamlit UI (`llm_errors` table).
- **Markdown & Calendar Exports (`backend/agents/reminders.py`, `backend/core/store.py`):**
  - Exports a full **Markdown report** (`storage/exports/meeting_report.md` + timestamped archive) including `owner`, `due`, `place`, `priority`, and `quote`.
  - Exports all action items that have an ISO `due` date to an RFC 5545 **`.ics` calendar file** (`storage/exports/meeting_tasks.ics`).
- **Live Purple & Blue AI Dashboard (`frontend/app.py`):** Auto-refreshing (`@st.fragment(run_every=2)`), HTML-escaped speaker-badged bilingual captions alongside top-fold **Action Items** (visible without scrolling), all-speaker labeled activity chart, confirmation prompt before **Reset DB** / **Replay Sample**, persistent search & priority filters, and 3D motion/parallax/cursor effects (`prefers-reduced-motion` aware).

---

## Project Structure

```text
meeting-analyzer-fromraghu/
├── .streamlit/config.toml            # Root Streamlit dark theme & browser config
├── backend/
│   ├── main.py                       # Selective live loop orchestrator & CLI
│   ├── sample_meeting.txt            # English sample meeting transcript
│   ├── sample_multilingual.txt       # Multilingual sample transcript (en/es/fr/ja/hi)
│   ├── agents/
│   │   ├── capture.py                # soundcard parallel loopback + mic capture
│   │   ├── transcribe.py             # faster-whisper chunk & .wav/.mp3 file STT + translation
│   │   ├── facts.py                  # Live date/time/place picker & key facts agent
│   │   ├── actions.py                # Strict JSON {task, owner, due, place, priority, quote} agent
│   │   ├── summary.py                # Rolling summary agent
│   │   └── reminders.py              # Deadlines agent & RFC 5545 .ics calendar exporter
│   └── core/
│       ├── llm.py                    # Local llama-swap/llama-server / Ollama / Gemini / Mock client
│       └── store.py                  # SQLite WAL persistence, auth, preferences, errors & exports
├── frontend/
│   ├── .streamlit/config.toml        # Frontend Streamlit theme config
│   ├── app.py                        # Auth gate, preferences, uploads, exports & 2s dashboard
│   └── components/
│       ├── transcript_view.py        # Escaped speaker-badged bilingual caption cards
│       ├── action_table.py           # Priority-badged action cards (owner, due, place, quote)
│       └── effects.py                # 3D intros, smooth loader, parallax & cursor glow
├── storage/
│   ├── data/                         # Runtime SQLite DB (meetings.db) & backend logs
│   └── exports/                      # Exported Markdown (.md) & Calendar (.ics) files
├── .env.example                      # Default environment template
├── requirements.txt                  # Python dependencies
├── run_app.ps1                       # One-command Windows launcher (backend + frontend)
└── run_demo.ps1                      # Alternate demo launcher
```

---

## Setup & Configuration

1. **Create a virtual environment & install dependencies**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
   *(If `python` triggers the Microsoft Store alias on Windows, invoke your installed `python.exe` path directly.)*

2. **Configure `.env`**
   ```powershell
   Copy-Item .env.example .env
   ```
   Key settings in `.env.example`:
   - **Local `llama-swap` / `llama-server` (default):** `LLM_PROVIDER=api`, `LLM_API_BASE_URL=http://localhost:8081/v1`, `LLM_API_MODEL=qwen2.5-3b`, `LLM_TIMEOUT_SECONDS=120` (no API key required for `localhost` / `127.0.0.1`).
   - **Local Ollama:** `LLM_PROVIDER=ollama`, `OLLAMA_BASE_URL=http://localhost:11434`, `OLLAMA_MODEL=qwen2.5:3b` (pull a model via `ollama pull` before running).
   - **Gemini API:** `LLM_PROVIDER=api` with `LLM_API_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai` + `LLM_API_MODEL=gemini-2.5-flash` + `LLM_API_KEY=...` (or `LLM_PROVIDER=gemini`).
   - **Offline Mock Mode:** `LLM_PROVIDER=mock` or pass `-Mock` / `--mock`.

---

## Running the App

### One-Command Launcher (Windows PowerShell)

```powershell
# Start backend + Streamlit frontend (clears prior meeting tables on startup)
.\run_app.ps1 -Reset

# Offline test without an API key or local LLM server
.\run_app.ps1 -Mock -Reset

# Live system loopback audio (Zoom / Meet / Teams)
.\run_app.ps1 -Mode loopback

# Parallel system loopback + microphone
.\run_app.ps1 -Mode both
```

### Manual Two-Terminal Launch

```powershell
# Terminal 1: Backend live loop (--mode demo|loopback|mic|both, --mock, --reset, --once)
python -m backend.main

# Terminal 2: Streamlit frontend
$env:PYTHONPATH="."; streamlit run frontend/app.py
```

---

## User Flow

1. **Sign In / Create Account:** Authenticate via the SQLite `users` gate (`hashlib.scrypt`).
2. **Retrieval Preferences:** Select capture source (`demo`, `loopback`, `mic`, or `both`), target comprehension language, and which insight modules to run.
3. **Live Control Room:** Watch Action Items and live bilingual captions side-by-side at the top fold (without scrolling), inspect dates/times/places, speaker-labeled charts, and structured action cards (`owner`, `due`, `place`, `priority`, verbatim `quote`); paste text or upload `.txt`, `.wav`, or `.mp3` files in the sidebar.
4. **Export Reports & Calendar:** Save/download both **Markdown reports** (`meeting_report.md`) and **`.ics` task calendars** (`meeting_tasks.ics`) from the sidebar.

---

## Known Limits

- **Place Extraction Rules (`backend/agents/facts.py`):** Deterministic place rules only match explicit preposition phrases (`in`/`at`/`on` + `Room`/`Building`/`Office`/`HQ`/`Hall`/`Campus`/`Floor`) or a fixed list of virtual tools/cities (`Zoom`, `Google Meet`, `Microsoft Teams`, `Slack`, `BrowserStack`, `Madrid`, `Paris`, `Tokyo`, `Bengaluru`, `London`, `New York`, `San Francisco`). Unlisted cities, informal lowercase venues (`"at the cafe"`), or places without prepositions rely on the LLM when configured.
- **Local Thinking Models:** Unbounded thinking models (such as `qwen3-4b-think` on CPU/hybrid GPU at `~8.5 tok/s`) can exceed `LLM_TIMEOUT_SECONDS` on JSON extraction calls; non-thinking local models (e.g. `qwen2.5:3b` or `qwen3-4b` with `enable_thinking: false`) are recommended for real-time loops.
- **Whisper Model Download:** First live audio run with `loopback`/`mic`/`.wav`/`.mp3` downloads the configured `WHISPER_MODEL` (`small`) from HuggingFace if not already cached locally.
