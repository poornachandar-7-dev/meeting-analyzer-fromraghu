# Meeting Analyzer

Real-time meeting conversation analyzer that captures audio, transcribes speech, and runs specialized AI agents to extract facts, action items, summaries, and reminders.

## Architecture

- **`frontend/`** — Streamlit dashboard for viewing live transcripts, action items, summaries, and exporting reports.
- **`backend/`** — Background live loop (`main.py`), specialized processing agents (`agents/`), and shared infrastructure (`core/` for SQLite persistence and Ollama/API LLM calls).
- **`storage/`** — Local runtime directory for the SQLite database (`data/`) and exported meeting notes (`exports/`).

Both the backend loop and Streamlit frontend share state through the SQLite database in `storage/data/`.

## Setup

1. **Create a virtual environment & install dependencies**
   ```bash
   python -m venv .venv
   # Windows
   .venv\Scripts\activate
   # macOS / Linux
   source .venv/bin/activate

   pip install -r requirements.txt
   ```

2. **Configure environment variables**
   ```bash
   cp .env.example .env
   ```
   By default `.env` is configured for **Demo Simulated Live Mode** (`INPUT_MODE=demo`) and the **Gemini API** (`LLM_PROVIDER=api`, `LLM_API_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai`, `LLM_API_MODEL=gemini-2.5-flash`). Paste your Gemini API key into `LLM_API_KEY=` in `.env` (or switch `LLM_PROVIDER` to `gemini`, `ollama`, or `mock`).

## Running the App

**One-Command Launcher (Windows PowerShell)**
```powershell
.\run_app.ps1 -Reset
# Offline test without an API key:
.\run_app.ps1 -Mock -Reset
# Live system loopback audio (Zoom / Meet / Teams):
.\run_app.ps1 -Mode loopback
```

Or run both processes manually from the **project root** in two separate terminals:

**1. Start the Backend (Live Loop)**
```bash
python -m backend.main
```

**2. Start the Frontend (Streamlit UI)**
```bash
# macOS / Linux
PYTHONPATH=. streamlit run frontend/app.py

# Windows (PowerShell)
$env:PYTHONPATH="."; streamlit run frontend/app.py
```

## Agents Overview

| Agent | File | Responsibility |
| :--- | :--- | :--- |
| **Capture** | `backend/agents/capture.py` | Records and chunks incoming audio |
| **Transcribe** | `backend/agents/transcribe.py` | Converts audio chunks into timestamped text |
| **Facts** | `backend/agents/facts.py` | Extracts key decisions, figures, and stated facts |
| **Actions** | `backend/agents/actions.py` | Identifies tasks, owners, and priorities |
| **Summary** | `backend/agents/summary.py` | Maintains rolling and end-of-meeting summaries |
| **Reminders** | `backend/agents/reminders.py` | Flags deadlines and scheduled follow-ups |

## Exports

Completed meeting summaries and action items are saved to `storage/exports/`.
