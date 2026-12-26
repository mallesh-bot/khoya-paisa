"""The only file that talks to Sarvam. AI reads and listens here; it never decides anything."""
import json
import os
import re
import threading
import time
from datetime import date
from pathlib import Path

from sarvamai import SarvamAI
from sarvamai.core.api_error import ApiError

from .errors import AppError
from .schemas import LEADS, SCHEMAS

PROMPT = (Path(__file__).parent / "prompts" / "leads_v1.txt").read_text(encoding="utf-8")
# The example shows one sentence holding two facts. Without it, live tests on 25 December 2026 missed 7 facts in 48; with it, none.
EXAMPLE = [
    {"role": "user", "content": "<transcript>\nHe was a clerk at Modern Mills in Nagpur. Maybe we bought Orient Paper shares too, in 1979.\n</transcript>"},
    {"role": "assistant", "content": json.dumps({"leads": [
        {"quote": "a clerk at Modern Mills", "kind": "employer", "value": "Modern Mills", "certain": True},
        {"quote": "in Nagpur", "kind": "place", "value": "Nagpur", "certain": True},
        {"quote": "Maybe we bought Orient Paper shares too", "kind": "company", "value": "Orient Paper", "certain": False},
        {"quote": "in 1979", "kind": "year", "value": "1979", "certain": True}]})},
]
NOT_IDENTITY = {"share_certificate", "client_master_list"}  # share and demat numbers can look like Aadhaar numbers
FINISHED = {"completed", "partially_completed", "failed", "rejected", "cancelled"}
READ_SECONDS, POLL_SECONDS = 180, 4
LANGUAGES = {"en": "en-IN", "hi": "hi-IN", "te": "te-IN", "ta": "ta-IN", "kn": "kn-IN", "ml": "ml-IN", "mr": "mr-IN", "bn": "bn-IN", "gu": "gu-IN", "pa": "pa-IN", "od": "od-IN"}
SCRIPTS = [(0x0900, "hi"), (0x0980, "bn"), (0x0A00, "pa"), (0x0A80, "gu"), (0x0B00, "od"), (0x0B80, "ta"), (0x0C00, "te"), (0x0C80, "kn"), (0x0D00, "ml")]
OLD_COMPANIES = json.loads((Path(__file__).parent / "core" / "old_companies.json").read_text(encoding="utf-8"))

_lock, _day, _calls = threading.Lock(), None, 0


def ready():
    return bool(os.environ.get("SARVAM_API_KEY"))


def _client():
    """Counts calls so that abuse of the public demo can't run up a large bill."""
    global _day, _calls
    if not ready():
        raise AppError("AI_NOT_SET_UP", "Automatic reading is switched off. You can type the details.", 503)
    with _lock:
        if _day != date.today():
            _day, _calls = date.today(), 0
        if _calls >= int(os.environ.get("KP_DAILY_AI_CALLS", "300")):
            raise AppError("AI_DAILY_LIMIT", "Automatic reading is paused for today. You can type the details.", 503)
        _calls += 1
    return SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"], timeout=60)


def _call(work):
    for attempt in range(4):
        try:
            return work()
        except ApiError as error:
            if error.status_code == 402:
                raise AppError("AI_NO_CREDITS", "Automatic reading is paused. You can type the details.", 503) from error
            if (error.status_code == 429 or (error.status_code or 0) >= 500) and attempt < 3:
                time.sleep(2 ** attempt)
                continue
            raise AppError("AI_FAILED", "Automatic reading didn't work this time. You can type the details.", 502, True) from error


def read_document(image: bytes, kind, side, language):
    """Returns {field: {value, confidence, bbox}}."""
    client = _client()
    job = _call(lambda: client.doc_ai.extract(file=[("paper.jpg", image, "image/jpeg")], schema=json.dumps(SCHEMAS[(kind, side)]),
                                              language=LANGUAGES.get(language, "en-IN"), mode="basic"))
    deadline = time.monotonic() + READ_SECONDS
    while (status := _call(lambda: client.doc_ai.get_status(job_id=job.job_id)).status) not in FINISHED:
        if time.monotonic() > deadline:
            raise AppError("AI_TOO_SLOW", "Reading is taking too long. You can type the details.", 504, True)
        time.sleep(POLL_SECONDS)
    if status not in ("completed", "partially_completed"):
        raise AppError("AI_COULD_NOT_READ", "We couldn't read this paper. You can type the details.", 422)
    answer = _plain(_call(lambda: client.doc_ai.get_results(job_id=job.job_id)))
    values, notes = answer.get("result") or {}, answer.get("annotations") or {}
    return {name: {"value": value if kind in NOT_IDENTITY else hide_aadhaar(value), **_note(notes.get(name))} for name, value in values.items()}


def _plain(answer):
    return answer if isinstance(answer, dict) else json.loads(answer.model_dump_json())


def _note(note):
    """The lowest confidence and the first position inside a field, which may be a list of rows."""
    scores, boxes = [], []

    def walk(node):
        if isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            if isinstance(node.get("confidence"), (int, float)):
                scores.append(node["confidence"])
                boxes.extend(s.get("bbox_norm") or s.get("region_norm") for s in node.get("sources") or [])
            else:
                for child in node.values():
                    walk(child)

    walk(note)
    return {"confidence": min(scores) if scores else 0, "bbox": next((b for b in boxes if b), None)}


def hide_aadhaar(value):
    """Keeps only the last four digits of anything shaped like an Aadhaar number."""
    if isinstance(value, str):
        return re.sub(r"(?<!\d)\d{4}[ -]?\d{4}[ -]?(\d{4})(?!\d)", r"XXXX XXXX \1", value)
    return value


def transcribe(audio: bytes, filename, language):
    client = _client()
    answer = _call(lambda: client.speech_to_text.transcribe(file=(filename, audio), model="saaras:v4", mode="transcribe",
                                                            language_code=LANGUAGES.get(language, "unknown"), keyterms=list(OLD_COMPANIES)))
    return (answer.transcript or "").strip()


def find_leads(transcript):
    client = _client()
    answer = _call(lambda: client.chat.completions_v2(
        model="sarvam-105b", temperature=0, reasoning_effort="low", max_tokens=4000,
        messages=[{"role": "system", "content": PROMPT}, *EXAMPLE, {"role": "user", "content": f"<transcript>\n{transcript}\n</transcript>"}],
        response_format={"type": "json_schema", "json_schema": {"name": "leads", "strict": True, "schema": LEADS}}))
    try:
        leads = json.loads(answer.choices[0].message.content)["leads"]
    except (TypeError, KeyError, ValueError):
        return []
    return keep_quoted(leads, transcript)


def keep_quoted(leads, transcript):
    """Drops any lead whose quote is not really in the transcript. This is what stops invented facts."""
    def squash(text):
        return re.sub(r"[\W_]+", "", str(text)).casefold()

    allowed = LEADS["properties"]["leads"]["items"]["properties"]["kind"]["enum"]
    spoken = squash(transcript)
    return [x for x in leads if isinstance(x, dict) and x.get("kind") in allowed and x.get("value") and squash(x.get("quote", "")) and squash(x["quote"]) in spoken]


def to_latin(name):
    """Latin spelling of a name written in an Indian script, or None if it is already Latin."""
    letter = next((c for c in name if ord(c) >= 0x0900 and ord(c) < 0x0D80), None)
    if letter is None:
        return None
    language = [code for start, code in SCRIPTS if ord(letter) >= start][-1]
    client = _client()
    return _call(lambda: client.text.transliterate(input=name, source_language_code=LANGUAGES[language], target_language_code="en-IN")).transliterated_text
