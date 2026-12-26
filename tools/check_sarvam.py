"""Calls every Sarvam service we use, once, and says what works. Costs about 5 rupees.

    set SARVAM_API_KEY first, then:  python tools/check_sarvam.py
"""
import io
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.stdout.reconfigure(encoding="utf-8")

from app import sarvam  # noqa: E402
from app.images import clean_image  # noqa: E402
from app.sample import papers  # noqa: E402


def check(name, work):
    start = time.monotonic()
    try:
        note, good = work()
    except Exception as error:
        note, good = f"{type(error).__name__}: {error} {error.__cause__ or ''}"[:300], False
    print(f"{'ok  ' if good else 'FAIL'} {name:28} {time.monotonic() - start:5.1f}s  {note}")
    return good


def read(paper, kind, side):
    def work():
        got = sarvam.read_document(clean_image((ROOT / "samples" / f"{paper}.jpg").read_bytes()), kind, side, "en")
        truth = papers()[paper]["fields"]
        squash = lambda v: "".join(c for c in str(v).lower() if c.isalnum())
        right = [k for k in truth if k in got and squash(got[k]["value"]) == squash(500 if k == "number_of_shares" else truth[k]["read"])]
        wrong = {k: got.get(k, {}).get("value") for k in truth if k not in right}
        marked = sum(1 for v in got.values() if v["bbox"])
        return f"{len(right)}/{len(truth)} right, {marked} with a position. Check: {wrong}", len(right) >= 0.8 * len(truth)
    return work


def speak_and_listen():
    client = sarvam._client()
    spoken = client.text_to_speech.convert(text="మా నాన్న టిస్కో కంపెనీ షేర్లు కొన్నారు.", language_code="te-IN", model="bulbul:v4-flash")
    import base64
    heard = sarvam.transcribe(base64.b64decode(spoken.audios[0]), "answer.wav", "te")
    return heard, "టిస్కో" in heard


if __name__ == "__main__":
    if not sarvam.ready():
        sys.exit("SARVAM_API_KEY is not set.")
    results = [
        check("Read a certificate", read("certificate_front", "share_certificate", "front")),
        check("Read a death certificate", read("death_certificate", "death_certificate", "front")),
        check("Speak, then listen (Telugu)", speak_and_listen),
        check("Find leads", lambda: (str(x := {(k["kind"], k["value"]) for k in sarvam.find_leads("My father bought TISCO shares in 1987. We lived in Jamshedpur.")}),
                                     x >= {("company", "TISCO"), ("year", "1987"), ("place", "Jamshedpur")})),
        check("Name to English letters", lambda: (x := sarvam.to_latin("వెంకట రావు"), "rao" in x.lower())),
    ]
    sys.exit(0 if all(results) else 1)
