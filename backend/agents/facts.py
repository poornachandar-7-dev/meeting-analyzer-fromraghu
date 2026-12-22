"""Key facts and live date/time/place extraction agent (regex + dateparser)."""

from datetime import date, datetime
import re
from typing import Optional

import dateparser
from dateparser.search import search_dates

from backend.core.llm import LLMClient

_EMPTY_MARKERS = {"none", "n/a", "no facts", "no key facts", "none."}

PLACE_RULE_LIMITS = (
    "Simple place rules only match explicit preposition phrases ('in/at/on ...') with "
    "known venue words (Room, Building, Office, HQ, Hall, Campus, Floor) or a fixed list "
    "of virtual tools/cities (Zoom, Google Meet, Microsoft Teams, Slack, Madrid, Paris, Tokyo, "
    "Bengaluru, London, New York, San Francisco). Unlisted cities, informal lowercase places "
    "('at the cafe'), or locations without a preposition are not matched deterministically."
)

_DATE_RE = re.compile(
    r"\b(?:"
    r"\d{4}-\d{2}-\d{2}|"
    r"(?:january|jan|february|feb|march|mar|april|apr|may|june|jun|july|jul|"
    r"august|aug|september|sept|sep|october|oct|november|nov|december|dec)\s+\d{1,2}(?:st|nd|rd|th)?(?:,\s*\d{4})?|"
    r"\d{1,2}\s+(?:january|jan|february|feb|march|mar|april|apr|may|june|jun|july|jul|"
    r"august|aug|september|sept|sep|october|oct|november|nov|december|dec)(?:\s+\d{4})?|"
    r"today|tomorrow|yesterday|in\s+\d+\s+(?:day|days|week|weeks)|next\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|week|month)|"
    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday"
    r")\b",
    re.IGNORECASE,
)

_TIME_RE = re.compile(
    r"\b(?:"
    r"\d{1,2}(?::\d{2})?\s*(?:am|pm)(?:\s*(?:est|edt|pst|pdt|cst|cdt|ist|utc|gmt))?|"
    r"\d{1,2}:\d{2}\s*(?:utc|gmt|est|pst|ist)?|"
    r"noon|midnight"
    r")\b",
    re.IGNORECASE,
)

_PLACE_RE = re.compile(
    r"\b(?:in|at|on)\s+(?:Room\s+[A-Za-z0-9-]+|Building\s+[A-Za-z0-9-]+|Floor\s+\d+|"
    r"(?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})\s+(?:Office|HQ|Room|Hall|Campus)|"
    r"Zoom|Google\s+Meet|Microsoft\s+Teams|Slack|BrowserStack|"
    r"Madrid|Paris|Tokyo|Bengaluru|London|New\s+York|San\s+Francisco)\b"
)

_NOISE_DATE_TOKENS = {"a", "an", "in", "on", "at", "by", "to", "for", "of", "or", "is", "it", "may"}


def _clean_line(line: str) -> str:
    return re.sub(r"^\s*(?:[-•*]|\d+[.)])\s*", "", line).strip()


def _parse_ref_datetime(meeting_date: Optional[str]) -> datetime:
    if meeting_date:
        try:
            d = date.fromisoformat(meeting_date)
            return datetime(d.year, d.month, d.day, 9, 0, 0)
        except ValueError:
            pass
    today = date.today()
    return datetime(today.year, today.month, today.day, 9, 0, 0)


def _format_resolved_date(raw_phrase: str, settings: dict) -> str:
    parsed = dateparser.parse(raw_phrase, languages=["en"], settings=settings)
    if parsed is not None:
        return f"Date: {raw_phrase} ({parsed.date().isoformat()})"
    return f"Date: {raw_phrase}"


def pick_dates_times_places(
    transcript_chunk: str,
    meeting_date: Optional[str] = None,
) -> list[str]:
    """Pick up dates (regex + dateparser), times (regex), and places (simple rules) live."""
    found: list[str] = []
    seen: set[str] = set()
    ref_dt = _parse_ref_datetime(meeting_date)
    dp_settings = {
        "RELATIVE_BASE": ref_dt,
        "PREFER_DATES_FROM": "future",
        "RETURN_AS_TIMEZONE_AWARE": False,
    }

    def _add(entry: str) -> None:
        key = entry.lower()
        if key not in seen:
            seen.add(key)
            found.append(entry)

    # 1. Explicit regex dates resolved with dateparser relative to meeting_date
    matched_date_phrases: set[str] = set()
    for match in _DATE_RE.finditer(transcript_chunk):
        raw_d = match.group(0).strip()
        matched_date_phrases.add(raw_d.lower())
        _add(_format_resolved_date(raw_d, dp_settings))

    # 2. Additional natural-language dates via dateparser.search_dates (e.g. "in 3 days", "1/15/2027")
    dp_hits = search_dates(transcript_chunk, languages=["en"], settings=dp_settings) or []
    for phrase, dt_val in dp_hits:
        clean_phrase = phrase.strip()
        low = clean_phrase.lower()
        if (
            len(clean_phrase) < 3
            or low in _NOISE_DATE_TOKENS
            or re.fullmatch(r"[\d,.\s]+", clean_phrase)
            or _TIME_RE.fullmatch(clean_phrase)
            or low in matched_date_phrases
            or any(low in existing or existing in low for existing in matched_date_phrases)
        ):
            continue
        _add(f"Date: {clean_phrase} ({dt_val.date().isoformat()})")

    # 3. Times via regex
    for match in _TIME_RE.finditer(transcript_chunk):
        _add(f"Time: {match.group(0).strip()}")

    # 4. Places via simple deterministic rules (see PLACE_RULE_LIMITS)
    for match in _PLACE_RE.finditer(transcript_chunk):
        val = re.sub(r"^(?:in|at|on)\s+", "", match.group(0).strip(), flags=re.IGNORECASE)
        _add(f"Place: {val}")

    return found


def extract_facts(
    transcript_chunk: str,
    llm: LLMClient,
    meeting_date: Optional[str] = None,
) -> list[str]:
    """Extract live dates, times, places, and key facts from a transcript chunk."""
    if not transcript_chunk.strip():
        return []

    ref_date = meeting_date or date.today().isoformat()
    prompt = (
        "Extract stated dates, times, places, and concise key facts or decisions from the meeting excerpt.\n"
        f"Meeting date (ISO): {ref_date}\n"
        "Format each item on its own line, prefixing dates/times/places as "
        "`Date: ...`, `Time: ...`, `Place: ...` when present, or plain concise fact lines. "
        "Do not guess anything not stated. If there are none, return exactly NONE.\n\n"
        f"{transcript_chunk}"
    )

    picked = pick_dates_times_places(transcript_chunk, meeting_date=ref_date)
    llm_lines: list[str] = []
    if llm.is_configured():
        response = llm.generate(prompt)
        for raw in response.splitlines():
            cleaned = _clean_line(raw)
            if not cleaned or cleaned.lower() in _EMPTY_MARKERS:
                continue
            llm_lines.append(cleaned)

    combined: list[str] = []
    seen: set[str] = set()
    for item in picked + llm_lines:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            combined.append(item)
    return combined
