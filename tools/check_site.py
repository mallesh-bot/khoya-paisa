"""Makes one full visit to a running site with fictional papers, then deletes it.

    python tools/check_site.py https://your-site      (add --free to skip the paid Sarvam steps)
"""
import sys
import time
from pathlib import Path

import httpx

PAPER = Path(__file__).resolve().parents[1] / "samples" / "certificate_front.jpg"


def check(name, ok, note=""):
    print("ok  " if ok else "FAIL", name, note)
    if not ok:
        sys.exit(1)


with httpx.Client(base_url=sys.argv[1], timeout=60) as web:
    home = web.get("/")
    check("home page", home.status_code == 200 and "Khoya Paisa" in home.text)
    names = web.get("/audio/manifest.json").json()
    clip = web.get(f"/audio/{names[0]}.mp3") if names else None
    check("voices", clip is not None and clip.status_code == 200 and clip.headers["content-type"].startswith("audio"), f"{len(names)} clips")

    sample = web.post("/api/sample").json()
    mine = {"X-Case-Token": sample["token"]}
    case = f"/api/cases/{sample['id']}"
    check("sample family", len(web.get(case, headers=mine).json()["documents"]) > 0)
    check("wrong key is refused", web.get(case, headers={"X-Case-Token": "wrong"}).status_code == 404)
    check("sample deleted", web.delete(case, headers=mine).status_code == 204 and web.get(case, headers=mine).status_code == 404)

    if "--free" not in sys.argv:
        made = web.post("/api/cases", json={"consent": True, "consent_version": "2026-12-25"}).json()
        mine, case = {"X-Case-Token": made["token"]}, f"/api/cases/{made['id']}"
        try:
            start = time.monotonic()
            sent = web.post(f"{case}/documents", headers=mine, data={"type": "share_certificate"}, files={"file": ("paper.jpg", PAPER.read_bytes(), "image/jpeg")})
            check("paper sent", sent.status_code == 201, "" if sent.status_code == 201 else sent.text[:200])
            while (paper := web.get(case, headers=mine).json()["documents"][0])["status"] == "reading" and time.monotonic() - start < 60:
                time.sleep(1)
            check("paper read", paper["status"] == "done" and len(paper["fields"]) > 5, f"{len(paper.get('fields', []))} details in {time.monotonic() - start:.0f}s")
            told = web.post(f"{case}/turns", headers=mine, data={"question_id": "Q1", "text": "My father bought TISCO shares in 1987."})
            check("leads found", told.status_code == 201 and "TISCO" in told.text)
        finally:
            check("case deleted", web.delete(case, headers=mine).status_code == 204)
