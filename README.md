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
   Set your LLM provider settings (e.g., local Ollama URL/model or API key) and database path in `.env`.

## Running the App

Run both processes from the **project root** (`meeting-analyzer/`) in two separate terminals:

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
