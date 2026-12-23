# Meeting Analyzer (MeetMind AI)

Parallel, multilingual real-time meeting analyzer built with **Streamlit**, **`soundcard`**, **`faster-whisper`**, **PydanticAI + Pydantic v2**, **SQLite (WAL mode)**, and **local `llama-swap` / `llama-server` / Ollama / Gemini** LLMs.

It captures live system loopback audio (Zoom, Google Meet, Microsoft Teams), microphone input, uploaded `.wav`/`.mp3`/`.txt` files, or simulated multilingual streams, auto-detects spoken languages, preserves verbatim original captions (`MM:SS–MM:SS`) with optional translation, and selectively runs 4 structured AI agents (`Transcription`, `Summary`, `Deadlines`, `Decisions`) plus live fact picking and `.ics`/Markdown exports.

---

## What Works

- **Authentication & Per-User Retrieval Preferences:** Sign Up / Sign In gate backed by SQLite `users` (`hashlib.scrypt` + 16-byte random salt) and `user_preferences`. Only the agents and streams you enable run in the backend loop.
- **Parallel Audio Capture (`soundcard` + `numpy`):** Captures rolling 4-second `16kHz` mono `float32` chunks from **System Loopback**, **Microphone**, or **Both in parallel**, alongside a **Simulated Live Multilingual Demo** mode.
- **Audio & Transcript File Upload (`.wav`, `.mp3`, `.txt`):** Upload `.wav` or `.mp3` audio recordings (decoded via `faster-whisper` / `PyAV`) or `.txt` transcripts from the sidebar to process them through the exact same transcription, translation, and selective analysis pipeline.
- **Multilingual Transcription Agent (`backend/agents/transcribe.py`):** Outputs structured `TranscriptSegment` models (`timestamp` as `MM:SS–MM:SS`, `language` as `English`/`Telugu`/`Mixed`/auto-detected, verbatim `transcription`, optional `translation`, `speaker`), marks low-confidence gaps as `[inaudible]`/`[unclear]`, and translates only when enabled in user preferences.
- **Structured Summary Agent (`backend/agents/summary.py`):** Uses **PydanticAI** to produce `MeetingSummary` (`overview`, `key_points`, `topics`) persisted in SQLite and rendered with topic badges.
- **Structured Deadline / Action Agent (`backend/agents/actions.py`):**
  - Uses **PydanticAI** (`DeadlineItem`) to extract `{task, owner, due, time, place, priority, quote}` using `MEETING_DATE` (or today's date) to resolve ISO `YYYY-MM-DD` `due` dates.
  - Uses `null` (`None`) for unstated fields without guessing, rejects any item whose verbatim `quote` is not found in the transcript, and deduplicates repeated `(task, owner, due)` entries in SQLite.
- **Structured Decision Agent (`backend/agents/decisions.py`):** Uses **PydanticAI** (`DecisionItem`: `{decision, owner, rationale, quote}`) with verbatim quote validation and SQLite deduplication (`decisions` table).
- **Live Date / Time / Place Fact Picker (`backend/agents/facts.py`):** Picks up explicit dates (regex + `dateparser` relative to `meeting_date`), times, and simple rule-based places live (`DATE`, `TIME`, `PLACE` badges) alongside LLM-extracted facts.
- **Error Visibility:** Logs LLM/timeout/bad-JSON errors with Python `logging` and surfaces them in the Streamlit UI (`llm_errors` table).
- **Markdown & Calendar Exports (`backend/agents/reminders.py`, `backend/core/store.py`):**
  - Exports a full **Markdown report** (`storage/exports/meeting_report.md` + timestamped archive) including rolling summary, key points, decisions, action items (`owner`, `due`, `time`, `place`, `priority`, `quote`), and reminders.
  - Exports all action items that have an ISO `due` date to an RFC 5545 **`.ics` calendar file** (`storage/exports/meeting_tasks.ics`).
- **MeetMind AI Dashboard (`frontend/app.py`):** Light-mode multi-page workspace (`Dashboard`, `New Analysis`, `Action Items`) with `@st.fragment(run_every=3)` live updates, **Original / Translated / Both** transcript view toggle, HTML-escaped speaker-badged captions, **Perform with AI** / **Perform All Pending** action execution buttons (`backend/agents/executor.py`), per-agent triggers (**Summary**, **Actions**, **Decisions**, **Facts**), **Decisions Logged** & **Pending Tasks** cards, speaker/priority charts, Markdown/ICS exports, and confirmation prompt before **Reset DB** / **Replay Sample**.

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
│   │   ├── transcribe.py             # faster-whisper TranscriptSegment (MM:SS-MM:SS, EN/TE/Mixed)
│   │   ├── summary.py                # PydanticAI MeetingSummary agent
│   │   ├── actions.py                # PydanticAI DeadlineItem {task, owner, due, time, place, priority, quote}
│   │   ├── executor.py               # PydanticAI ActionExecutionResult agent to perform action items
│   │   ├── decisions.py              # PydanticAI DecisionItem {decision, owner, rationale, quote}
│   │   ├── facts.py                  # Live date/time/place picker & key facts extractor
│   │   └── reminders.py              # Deadlines helper & RFC 5545 .ics calendar exporter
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
