import io
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app import main, sarvam
from app.errors import AppError
from app.main import app, store
from app.sample import papers
from app.store import ROWS, CaseRow, now

CONSENT = {"language": "en", "consent": True, "consent_version": "2026-12-25"}


@pytest.fixture
def web():
    main._recent.clear()
    with TestClient(app) as client:
        yield client


def start(web, path="/api/cases", body=CONSENT):
    made = web.post(path, json=body if path == "/api/cases" else None).json()
    return made["id"], {"X-Case-Token": made["token"]}


def photo(blurry=False, size=(1200, 900), kind="JPEG"):
    image = Image.new("RGB", size, "white")
    if not blurry:
        pen = ImageDraw.Draw(image)
        for y in range(20, size[1], 24):
            pen.text((20, y), "SHARE CERTIFICATE " * 12, fill="black")
    out = io.BytesIO()
    image.save(out, kind)
    return out.getvalue()


def upload(web, case, key, data=None, kind="share_certificate", **form):
    return web.post(f"/api/cases/{case}/documents", headers=key, files={"file": ("p.jpg", data or photo(), "image/jpeg")}, data={"type": kind, **form})


def code(response):
    return response.json()["error"]["code"]


def test_no_case_without_consent(web):
    assert web.post("/api/cases", json={**CONSENT, "consent": False}).status_code == 422
    assert web.post("/api/cases", json={"language": "en"}).status_code == 422


def test_sample_family_from_three_problems_to_a_finished_file(web):
    case, key = start(web, "/api/sample")
    data = web.get(f"/api/cases/{case}", headers=key).json()
    assert data["open_items"] == 3 and not data["ready"]
    assert web.get(f"/api/cases/{case}/drafts/D3", headers=key).status_code == 409

    shares = next(i for i in data["items"] if i["code"] == "R08")
    assert (shares["shares"], shares["counted"]) == (490, 500)
    data = web.patch(f"/api/fields/{shares['field_id']}", headers=key, json={"value": 500}).json()
    for paper in data["sample_papers"]:
        data = web.post(f"/api/cases/{case}/sample-papers/{paper['paper']}", headers=key).json()
    assert data["open_items"] == 0 and data["ready"] and data["sample_papers"] == []
    assert [d["code"] for d in data["drafts"]] == ["D2", "D3", "D4", "D5", "D6"]
    for draft in data["drafts"]:
        file = web.get(f"/api/cases/{case}/drafts/{draft['code']}", headers=key)
        assert file.status_code == 200 and file.content[:2] == b"PK"


def test_one_familys_key_never_opens_another_case(web):
    mine, my_key = start(web, "/api/sample")
    other, other_key = start(web, "/api/sample")
    theirs = web.get(f"/api/cases/{other}", headers=other_key).json()
    document, field = theirs["documents"][0]["id"], theirs["documents"][0]["fields"]["holder_name"]["id"]
    tries = [web.get(f"/api/cases/{other}", headers=my_key), web.delete(f"/api/cases/{other}", headers=my_key), web.get(f"/api/documents/{document}/image", headers=my_key),
             web.delete(f"/api/documents/{document}", headers=my_key), web.patch(f"/api/fields/{field}", headers=my_key, json={"value": "x"}),
             web.get(f"/api/cases/{other}/drafts/D6", headers=my_key), web.put(f"/api/cases/{other}/facts", headers=my_key, json={}),
             web.put(f"/api/cases/{other}/heirs", headers=my_key, json=[]), web.post(f"/api/cases/{other}/turns", headers=my_key, data={"question_id": "Q1", "text": "x"})]
    assert [t.status_code for t in tries] == [404] * len(tries)
    assert web.get(f"/api/cases/{mine}").status_code == 422, "no key at all"


def test_without_ai_people_can_type_everything(web):
    case, key = start(web)
    assert upload(web, case, key).status_code == 201
    document = web.get(f"/api/cases/{case}", headers=key).json()["documents"][0]
    assert document["status"] == "typing" and document["error"] == "AI_NOT_SET_UP"
    field = document["fields"]["holder_name"]
    assert field["value"] is None and not field["confirmed"]
    data = web.patch(f"/api/fields/{field['id']}", headers=key, json={"value": "K. VENKAT RAO"}).json()
    assert data["documents"][0]["fields"]["holder_name"]["confirmed"]


def test_ai_values_wait_for_a_person(web, monkeypatch):
    monkeypatch.setattr(sarvam, "read_document", lambda *_: {"holder_name": {"value": "K RAO", "confidence": 0.99, "bbox": [0, 0, 1, 1]}, "made_up": {"value": 1, "confidence": 1, "bbox": None}})
    case, key = start(web)
    upload(web, case, key)
    fields = web.get(f"/api/cases/{case}", headers=key).json()["documents"][0]["fields"]
    assert fields["holder_name"]["value"] == "K RAO" and not fields["holder_name"]["confirmed"] and "made_up" not in fields


def test_a_correction_never_overwrites_what_was_read(web):
    case, key = start(web, "/api/sample")
    field = web.get(f"/api/cases/{case}", headers=key).json()["documents"][0]["fields"]["holder_name"]
    data = web.patch(f"/api/fields/{field['id']}", headers=key, json={"value": "K. VENKATA RAO"}).json()
    after = data["documents"][0]["fields"]["holder_name"]
    assert (after["read"], after["value"]) == ("K. VENKAT RAO", "K. VENKATA RAO")


@pytest.mark.parametrize("data,expected", [
    (photo(blurry=True), "IMAGE_TOO_BLURRY"), (photo(size=(300, 200)), "IMAGE_TOO_SMALL"), (b"not an image", "FILE_NOT_READABLE"),
    (b"GIF89a" + b"0" * 50, "FILE_NOT_READABLE"), (b"%PDF-broken", "FILE_NOT_READABLE"), (b"\xff\xd8" + b"0" * (10 * 1024 * 1024 + 5), "FILE_TOO_LARGE"),
])
def test_bad_files_are_refused_before_any_ai_call(web, monkeypatch, data, expected):
    monkeypatch.setattr(sarvam, "read_document", lambda *_: pytest.fail("AI was called"))
    case, key = start(web)
    assert code(upload(web, case, key, data)) == expected
    assert web.get(f"/api/cases/{case}", headers=key).json()["documents"] == []


def test_png_and_a_second_photo_replaces_the_first(web):
    case, key = start(web)
    upload(web, case, key)
    data = upload(web, case, key, photo(kind="PNG")).json()
    assert len(data["documents"]) == 1
    image = web.get(f"/api/documents/{data['documents'][0]['id']}/image", headers=key)
    assert image.content[:2] == b"\xff\xd8", "always stored as a clean JPEG"


def test_aadhaar_picture_is_never_stored_and_the_number_is_cut(web, monkeypatch):
    monkeypatch.setattr(sarvam, "read_document", lambda *_: {"id_number": {"value": sarvam.hide_aadhaar("1234 5678 9012"), "confidence": 0.9, "bbox": None}})
    case, key = start(web)
    document = upload(web, case, key, kind="aadhaar", role="claimant").json()["documents"][0]
    assert not document["has_image"] and code(web.get(f"/api/documents/{document['id']}/image", headers=key)) == "NO_IMAGE"
    field = web.get(f"/api/cases/{case}", headers=key).json()["documents"][0]["fields"]["id_number"]
    assert field["value"] == "XXXX XXXX 9012"
    data = web.patch(f"/api/fields/{field['id']}", headers=key, json={"value": "123456789012"}).json()
    assert data["documents"][0]["fields"]["id_number"]["value"] == "XXXX XXXX 9012"


def test_files_on_disk_are_encrypted_and_delete_leaves_nothing(web):
    case, key = start(web)
    document = upload(web, case, key).json()["documents"][0]["id"]
    field = web.get(f"/api/cases/{case}", headers=key).json()["documents"][0]["fields"]["holder_name"]["id"]
    web.patch(f"/api/fields/{field}", headers=key, json={"value": "UNIQUE PERSON NAME"})
    web.post(f"/api/cases/{case}/turns", headers=key, data={"question_id": "Q1", "text": "He worked at the mill"})
    saved = store._path(document).read_bytes()
    assert b"\xff\xd8" != saved[:2] and store.read_file(document)[:2] == b"\xff\xd8"

    assert web.delete(f"/api/cases/{case}", headers=key).status_code == 204
    assert not store._path(document).exists()
    with store.session() as session:
        assert session.get(CaseRow, case) is None
        for row in ROWS:
            assert session.query(row).filter(row.case_id == case).count() == 0
    assert b"UNIQUE PERSON NAME" not in b"".join(p.read_bytes() for p in store.files.parent.glob("khoya.db*"))
    assert web.get(f"/api/cases/{case}", headers=key).status_code == 404


def test_cases_expire_after_a_day(web):
    case, key = start(web)
    with store.session() as session:
        row = session.get(CaseRow, case)
        row.expires_at = now() - timedelta(seconds=1)
        session.add(row)
        session.commit()
    assert web.get(f"/api/cases/{case}", headers=key).status_code == 404
    store.delete_expired()
    with store.session() as session:
        assert session.get(CaseRow, case) is None


def test_interview_keeps_words_when_ai_is_off(web):
    case, key = start(web)
    data = web.post(f"/api/cases/{case}/turns", headers=key, data={"question_id": "Q2", "text": "We had papers from TISCO"}).json()
    assert data["turns"][0]["transcript"] == "We had papers from TISCO" and data["leads"] == [] and data["note"] == "AI_NOT_SET_UP"
    assert web.delete(f"/api/turns/{data['turns'][0]['id']}", headers=key).json()["turns"] == []
    assert code(web.post(f"/api/cases/{case}/turns", headers=key, data={"question_id": "Q2", "text": "  "})) == "NO_SPEECH"


def test_interview_with_ai(web, monkeypatch):
    monkeypatch.setattr(sarvam, "transcribe", lambda *_: "We had papers from TISCO")
    monkeypatch.setattr(sarvam, "find_leads", lambda text: sarvam.keep_quoted([{"kind": "company", "value": "TISCO", "quote": "papers from TISCO", "certain": True}], text))
    case, key = start(web)
    data = web.post(f"/api/cases/{case}/turns", headers=key, data={"question_id": "Q2"}, files={"audio": ("a.webm", b"x" * 100, "audio/webm")}).json()
    assert data["leads"][0]["today"] == "Tata Steel"
    assert web.patch(f"/api/leads/{data['leads'][0]['id']}", headers=key, json={"status": "kept"}).json()["leads"][0]["status"] == "kept"


def test_invented_facts_are_dropped():
    said = "మా నాన్న టిస్కో లో పని చేశారు. We had some papers."
    leads = [{"kind": "company", "value": "TISCO", "quote": "టిస్కో లో", "certain": True}, {"kind": "company", "value": "Infosys", "quote": "shares of Infosys", "certain": True},
             {"kind": "company", "value": "X", "quote": "", "certain": True}, {"kind": "password", "value": "x", "quote": "some papers", "certain": True}, "junk"]
    assert [x["value"] for x in sarvam.keep_quoted(leads, said)] == ["TISCO"]


def test_review_only_settles_a_question_that_was_asked(web):
    case, key = start(web, "/api/sample")
    assert code(web.post(f"/api/cases/{case}/reviews", headers=key, json={"subject": "holder:share_certificate:death_certificate", "decision": "same"})) == "NOTHING_TO_REVIEW"


@pytest.mark.parametrize("body", [{"surprise": 1}, {"owner_alive": "maybe"}, {"price_paise": -5}, {"price_date": "2999-01-01"}])
def test_bad_answers_are_refused(web, body):
    case, key = start(web)
    assert web.put(f"/api/cases/{case}/facts", headers=key, json=body).status_code == 422


def test_abuse_limits(web):
    assert [web.post("/api/cases", json=CONSENT).status_code for _ in range(21)][-1] == 429


def test_daily_ai_limit(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test")
    monkeypatch.setenv("KP_DAILY_AI_CALLS", "1")
    monkeypatch.setattr(sarvam, "_day", None)
    sarvam._client()
    with pytest.raises(AppError, match="AI_DAILY_LIMIT"):
        sarvam._client()


def test_private_files_cannot_be_reached_from_the_web(web):
    for path in ("/../backend/app/main.py", "/..%2f..%2fbackend/data/dev.key", "/%2e%2e/PRD.md"):
        body = web.get(path).text
        assert "FastAPI" not in body and "Product Requirements" not in body
    assert web.get("/api/nothing").status_code == 404


def test_every_sample_paper_has_a_picture():
    from app.sample import FOLDER
    for name in papers():
        assert (FOLDER / f"{name}.jpg").exists()


def test_answers_from_the_worth_check_are_not_asked_again(web):
    made = web.post("/api/cases", json={**CONSENT, "estimate": {"shares_changed": "unknown", "price_paise": 41250, "traded": "yes"}}).json()
    facts = web.get(f"/api/cases/{made['id']}", headers={"X-Case-Token": made["token"]}).json()["facts"]
    assert facts == {"shares_changed": "unknown", "price_paise": 41250, "traded": "yes"}
    for bad in ({"price_paise": 0}, {"traded": "maybe"}, {"owner_alive": "yes"}):
        assert web.post("/api/cases", json={**CONSENT, "estimate": bad}).status_code == 422


@pytest.mark.parametrize("soft,confidence", [(True, 0.79), (False, 0.95)])
def test_a_soft_photo_is_never_called_clear(web, monkeypatch, soft, confidence):
    monkeypatch.setattr(sarvam, "read_document", lambda *_: {"certificate_number": {"value": "00231", "confidence": 0.95, "bbox": None}})
    monkeypatch.setattr(main, "is_soft", lambda _: soft)
    case, key = start(web)
    upload(web, case, key)
    fields = web.get(f"/api/cases/{case}", headers=key).json()["documents"][0]["fields"]
    assert fields["certificate_number"]["confidence"] == confidence


def test_a_key_made_by_the_host_works(tmp_path, monkeypatch):
    """Render makes keys in ordinary base64, with + and /."""
    from app.store import Store
    monkeypatch.setenv("KP_KEY", "+/8=".replace("8=", "/7") * 10 + "+/8=")
    box = Store(tmp_path, in_memory=True)
    box.save_file("a", b"paper")
    assert box.read_file("a") == b"paper"
