"""Records every spoken text with Bulbul, once, so the app plays it instantly and never pays for it again.

    set SARVAM_API_KEY first, then:  python tools/make_audio.py
Only missing or changed texts are recorded. Needs ffmpeg. A native speaker should check the wording before this runs.
"""
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from sarvamai import SarvamAI  # noqa: E402

from app import sarvam  # noqa: E402

AUDIO, TEXT = ROOT / "frontend" / "public" / "audio", ROOT / "frontend" / "src" / "text"
MODEL, PACE, WARMTH = "bulbul:v4-flash", 0.94, 0.7
# Without a named voice, Bulbul uses an advertising voice. These are its companion and care voices, made for calm conversation.
VOICES = {"en": "aparna_en_companion", "hi": "aparna_hi_customer", "te": "sravani_te_companion", "ta": "nila_ta_customer", "kn": "sahana_kn_customer",
          "ml": "anagha_ml_companion", "mr": "ishita_mr_conversational", "bn": "roopa_bn_conversational", "gu": "pooja_gu_conversational",
          "pa": "harpreet_pa_narration", "od": "rashmita_or_companion"}


def spoken(texts):
    """IEPF is read letter by letter, except in form names such as IEPF-5."""
    return {k: re.sub(r"IEPF(?!-)", "I E P F", v) for k, v in texts.items() if k.endswith(".say") or (len(k) == 2 and k[0] == "Q") or re.fullmatch(r"q\.[a-z_]+", k)}


def record(job):
    language, key, text = job
    answer = sarvam._call(lambda: CLIENT.text_to_speech.convert(
        text=text, language_code=sarvam.LANGUAGES[language], model=MODEL, speaker=VOICES[language], pace=PACE, temperature=WARMTH,
        enable_preprocessing=True, speech_sample_rate=24000, output_audio_codec="wav"))
    folder = AUDIO / language
    folder.mkdir(parents=True, exist_ok=True)
    # Even loudness across voices, and small files for slow phones.
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "-", "-af", "loudnorm=I=-18:TP=-2:LRA=9", "-ar", "24000", "-ac", "1", "-b:a", "48k", str(folder / f"{key}.mp3")],
                   input=base64.b64decode(answer.audios[0]), check=True)
    return f"{language}/{key}"


if __name__ == "__main__":
    if not sarvam.ready():
        sys.exit("SARVAM_API_KEY is not set.")
    CLIENT = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"], timeout=60)
    marks = AUDIO / "texts.json"
    old = json.loads(marks.read_text()) if marks.exists() else {}
    jobs, new = [], {}
    for language in VOICES:
        for key, text in spoken(json.loads((TEXT / f"{language}.json").read_text(encoding="utf-8"))).items():
            name, mark = f"{language}/{key}", hashlib.sha256(f"{MODEL}{VOICES[language]}{PACE}{WARMTH}{text}".encode()).hexdigest()[:16]
            new[name] = mark
            if old.get(name) != mark or not (AUDIO / f"{name}.mp3").exists():
                jobs.append((language, key, text))
    print(f"{len(jobs)} to record, {sum(len(j[2]) for j in jobs)} letters, about ₹{sum(len(j[2]) for j in jobs) * 0.002:.0f}".encode("ascii", "replace").decode())
    with ThreadPoolExecutor(4) as pool:
        for name in pool.map(record, jobs):
            print("recorded", name)
    marks.write_text(json.dumps(new, indent=1))
    (AUDIO / "manifest.json").write_text(json.dumps(sorted(n for n in new if (AUDIO / f"{n}.mp3").exists())))
