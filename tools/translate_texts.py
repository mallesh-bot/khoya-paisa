"""Translates new or changed English texts into the other languages with Sarvam 105B.

    python tools/translate_texts.py            (all)      python tools/translate_texts.py te ta      (some)
Hindi is written by hand and never touched. A native speaker should check the others.
"""
import hashlib
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from sarvamai import SarvamAI  # noqa: E402

from app import sarvam  # noqa: E402
from app.errors import AppError  # noqa: E402

TEXT, MARKS = ROOT / "frontend" / "src" / "text", ROOT / "tools" / "translated.json"
NAMES = {"te": "Telugu", "ta": "Tamil", "kn": "Kannada", "ml": "Malayalam", "mr": "Marathi", "bn": "Bengali", "gu": "Gujarati", "pa": "Punjabi (Gurmukhi script)", "od": "Odia"}
STARTS = {"te": 0x0C00, "ta": 0x0B80, "kn": 0x0C80, "ml": 0x0D00, "mr": 0x0900, "bn": 0x0980, "gu": 0x0A80, "pa": 0x0A00, "od": 0x0B00}
# The only words that may stay in English letters.
LATIN = set("sebi iepf isr nse bse pan kyc aadhaar word pdf jpg png com gov in www mb id bharat loom mills kondapalli venkata venkat rao client master list".split())
PROMPT = """You translate the texts of an app that helps Indian families claim money from old share certificates. Many readers are grandparents.
Translate each English value into {language}. Rules:
- Use simple, warm, everyday spoken {language}, with the polite form of "you". Do not translate word for word.
- Keep the exact legal meaning. Never add, remove or soften a warning, number or condition.
- Copy anything in {{curly braces}} exactly. Copy form names, codes and amounts exactly: SEBI, IEPF, IEPF-5, ISR-2, NSE, BSE, PAN, KYC, Aadhaar, Word, rupee amounts and dates.
- Use Western digits (0-9). Write every other word in {language} script, including the app name.
- Never leave an English word in English letters, except those codes. Write words such as share, claim, registrar or certificate in {language} script.
- Short labels stay short: they are buttons.
Return one JSON object with exactly the same keys and translated values."""


def problems(code, key, english, text):
    if not isinstance(text, str) or not text.strip():
        return "empty"
    if sorted(re.findall(r"\{\w+\}", english)) != sorted(re.findall(r"\{\w+\}", text)):
        return "placeholder"
    if not set(re.findall(r"\d+", english)) <= set(re.findall(r"\d+", text)):
        return "number"
    words = [w for w in re.findall(r"[A-Za-z]{2,}", re.sub(r"\{\w+\}", "", text)) if w.lower() not in LATIN]
    if words:
        return "English left in: " + " ".join(words[:4])
    foreign = [c for c in text if 0x0900 <= ord(c) < 0x0D80 and c not in "।॥" and not STARTS[code] <= ord(c) < STARTS[code] + 0x80]
    return "mixed scripts" if foreign else None


def together(client, code, part):
    schema = {"type": "object", "properties": {k: {"type": "string"} for k in part}, "required": list(part), "additionalProperties": False}
    answer = client.chat.completions_v2(
        model="sarvam-105b", temperature=0, reasoning_effort="low", max_tokens=8000,
        messages=[{"role": "system", "content": PROMPT.format(language=NAMES[code])}, {"role": "user", "content": json.dumps(part, ensure_ascii=False)}],
        response_format={"type": "json_schema", "json_schema": {"name": "texts", "strict": True, "schema": schema}})
    return json.loads(answer.choices[0].message.content)


def plainly(client, code, english):
    answer = client.chat.completions_v2(
        model="sarvam-105b", temperature=0.4, reasoning_effort="low", max_tokens=8000,
        messages=[{"role": "system", "content": PROMPT.format(language=NAMES[code]).rsplit("\n", 1)[0] + "\nReturn only the translation."}, {"role": "user", "content": english}])
    return answer.choices[0].message.content


def translator(client, code, english):
    return client.text.translate(input=english, source_language_code="en-IN", target_language_code=sarvam.LANGUAGES[code], model="mayura:v1",
                                 mode="modern-colloquial", numerals_format="international").translated_text


def translate(client, code, texts):
    """Returns the good translations. 105B sees the lines together; any line it leaves in English is asked for alone, in other ways."""
    good, why = {}, {}
    try:
        first = sarvam._call(lambda: together(client, code, texts))
    except (AppError, TypeError, ValueError):
        first = {}
    for key, english in texts.items():
        for ask in (lambda: first.get(key), lambda: plainly(client, code, english), lambda: translator(client, code, english), lambda: plainly(client, code, english)):
            try:
                text = sarvam._call(ask)
            except AppError:
                text = None
            why[key] = problems(code, key, english, text)
            if not why[key]:
                good[key] = text.strip().strip('"')
                break
    return good, {k: why[k] for k in texts if k not in good}


if __name__ == "__main__":
    client = SarvamAI(api_subscription_key=sarvam.os.environ["SARVAM_API_KEY"], timeout=120)
    english = json.loads((TEXT / "en.json").read_text(encoding="utf-8"))
    marks = json.loads(MARKS.read_text()) if MARKS.exists() else {}
    mark = {k: hashlib.sha256(v.encode()).hexdigest()[:12] for k, v in english.items()}
    old = {c: json.loads((TEXT / f"{c}.json").read_text(encoding="utf-8")) if (TEXT / f"{c}.json").exists() else {} for c in NAMES}
    jobs = []
    for code in sys.argv[1:] or NAMES:
        todo = [k for k in english if k not in old[code] or marks.get(code, {}).get(k) != mark[k] or problems(code, k, english[k], old[code][k])]
        jobs += [(code, {k: english[k] for k in todo[at:at + 8]}) for at in range(0, len(todo), 8)]
    print(len(jobs), "requests", flush=True)
    failed = 0
    with ThreadPoolExecutor(4) as pool:
        for (code, _), (good, bad) in zip(jobs, pool.map(lambda j: translate(client, *j), jobs)):
            old[code].update(good)
            marks.setdefault(code, {}).update({k: mark[k] for k in good})
            failed += len(bad)
            for key, reason in bad.items():
                print("not translated:", code, key, reason, flush=True)  # the app shows English for these
            (TEXT / f"{code}.json").write_text(json.dumps({k: old[code][k] for k in english if k in old[code]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
            MARKS.write_text(json.dumps(marks, indent=1) + "\n", newline="\n")
    print("done,", failed, "left in English")
