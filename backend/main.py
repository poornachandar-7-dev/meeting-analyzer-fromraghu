"""Live loop orchestrator for capturing and analyzing meetings."""

import os
import time
from dotenv import load_dotenv

from backend.core.store import MeetingStore
from backend.core.llm import LLMClient
from backend.agents.capture import capture_chunk
from backend.agents.transcribe import transcribe_chunk
from backend.agents.facts import extract_facts
from backend.agents.actions import extract_actions
from backend.agents.summary import update_summary
from backend.agents.reminders import extract_reminders

load_dotenv()


def run_live_loop() -> None:
    db_path = os.getenv("DB_PATH", "storage/data/meetings.db")
    chunk_seconds = int(os.getenv("AUDIO_CHUNK_SECONDS", "10"))
    loop_interval = float(os.getenv("LOOP_INTERVAL_SECONDS", "2"))

    store = MeetingStore(db_path)
    llm = LLMClient()

    print("Meeting Analyzer backend started. Press Ctrl+C to stop.")
    try:
        while True:
            audio_chunk = capture_chunk(duration_seconds=chunk_seconds)
            text = transcribe_chunk(audio_chunk)

            if text:
                store.add_transcript(text)

                facts = extract_facts(text, llm)
                for fact in facts:
                    store.add_fact(fact)

                actions = extract_actions(text, llm)
                for action in actions:
                    store.add_action(action)

                reminders = extract_reminders(text, llm)
                for reminder in reminders:
                    store.add_reminder(reminder)

                previous_summary = store.get_latest_summary()
                new_summary = update_summary(previous_summary, text, llm)
                if new_summary:
                    store.save_summary(new_summary)

            time.sleep(loop_interval)
    except KeyboardInterrupt:
        print("\nStopping Meeting Analyzer backend.")


if __name__ == "__main__":
    run_live_loop()
