"""Checks what we send to Sarvam and how we read its answers, using a stand-in for its server.

The response shapes are copied from Sarvam's documentation (25 December 2026). `tools/check_sarvam.py` checks the real service.
"""
import json

import httpx
import pytest
from sarvamai import SarvamAI

from app import sarvam
from app.errors import AppError


@pytest.fixture
def fake(monkeypatch):
    """Give it a function(request) -> httpx.Response; it records every request."""
    seen = []

    def install(answer):
        def handle(request):
            request.read()
            seen.append(request)
            return answer(request, len(seen))
        client = SarvamAI(api_subscription_key="test-key", httpx_client=httpx.Client(transport=httpx.MockTransport(handle)))
        monkeypatch.setattr(sarvam, "_client", lambda: client)
        monkeypatch.setattr(sarvam.time, "sleep", lambda _: None)
        return seen
    return install


USAGE = {"pages_total": 1, "pages_processed": 1, "pages_succeeded": 1, "pages_failed": 0}


def leaf(confidence, box):
    return {"confidence": confidence, "sources": [{"page_num": 1, "document_id": "d", "filename": "paper.jpg", "bbox_norm": box}] if box else []}


def document_ai(result, notes, states=("pending", "running", "completed")):
    waiting = iter(states[1:])

    def answer(request, _):
        path = request.url.path
        if path.endswith("/job/extract"):
            return httpx.Response(200, json={"job_id": "j1", "run_id": "r1", "status": states[0]})
        if path.endswith("/status"):
            return httpx.Response(200, json={"job_id": "j1", "type": "extract", "status": next(waiting), "usage": USAGE, "created_at": "2026-12-25T00:00:00Z", "updated_at": "2026-12-25T00:00:00Z"})
        return httpx.Response(200, json={"job_id": "j1", "type": "extract", "status": "completed", "usage": USAGE, "result": result, "annotations": notes, "source_map": {}, "documents": [], "version": 1})
    return answer


def test_reading_a_certificate(fake):
    seen = fake(document_ai(
        {"holder_name": "K. VENKAT RAO", "distinctive_ranges": [{"from": "0012501", "to": "0013000"}], "relative_name": None},
        {"holder_name": leaf(0.98, [0.2, 0.4, 0.3, 0.5]), "distinctive_ranges": [{"from": leaf(0.9, [0.1, 0.1, 0.2, 0.2]), "to": leaf(0.6, [0.3, 0.1, 0.4, 0.2])}], "relative_name": leaf(0, None)}))
    got = sarvam.read_document(b"jpeg", "share_certificate", "front", "hi")
    assert got["holder_name"] == {"value": "K. VENKAT RAO", "confidence": 0.98, "bbox": [0.2, 0.4, 0.3, 0.5]}
    assert got["distinctive_ranges"]["confidence"] == 0.6, "a list is only as sure as its weakest part"
    assert got["relative_name"] == {"value": None, "confidence": 0, "bbox": None}

    first = seen[0]
    form = first.content.decode("latin-1")
    assert first.method == "POST" and first.url.path == "/doc-ai/v1/job/extract" and first.headers["api-subscription-key"] == "test-key"
    assert 'name="language"' in form and "hi-IN" in form and "language_code" not in form
    assert 'name="schema"' in form and "distinctive_ranges" in form and 'filename="paper.jpg"' in form


def test_reading_never_returns_a_full_aadhaar_number(fake):
    fake(document_ai({"id_number": "1234 5678 9012", "name": "A B"}, {"id_number": leaf(0.9, None), "name": leaf(0.9, None)}))
    assert sarvam.read_document(b"jpeg", "aadhaar", "front", "en")["id_number"]["value"] == "XXXX XXXX 9012"


def test_a_demat_number_is_not_mistaken_for_aadhaar(fake):
    fake(document_ai({"id_number": "1234 5678 9012 3456"}, {"id_number": leaf(0.9, None)}))
    assert sarvam.read_document(b"jpeg", "client_master_list", "front", "en")["id_number"]["value"] == "1234 5678 9012 3456"


def test_a_failed_job_asks_people_to_type(fake):
    fake(document_ai({}, {}, ("pending", "failed")))
    with pytest.raises(AppError, match="AI_COULD_NOT_READ"):
        sarvam.read_document(b"jpeg", "pan", "front", "en")


@pytest.mark.parametrize("status,tries,expected", [(429, 4, "AI_FAILED"), (503, 4, "AI_FAILED"), (402, 1, "AI_NO_CREDITS"), (403, 1, "AI_FAILED")])
def test_failures_retry_only_when_it_can_help(fake, status, tries, expected):
    seen = fake(lambda *_: httpx.Response(status, json={"error": {"message": "x", "code": "x"}}))
    with pytest.raises(AppError, match=expected):
        sarvam.transcribe(b"audio", "answer.webm", "te")
    # The SDK has its own quiet retries on top of ours, so only the lower limit is exact.
    assert len(seen) >= tries and (tries > 1 or len(seen) == 1)


def test_listening(fake):
    seen = fake(lambda *_: httpx.Response(200, json={"request_id": "r", "transcript": " మా నాన్న TISCO లో ", "language_code": "te-IN"}))
    assert sarvam.transcribe(b"audio", "answer.webm", "te") == "మా నాన్న TISCO లో"
    form = seen[0].content.decode("latin-1")
    assert seen[0].url.path == "/speech-to-text" and "saaras:v4" in form and "te-IN" in form and "transcribe" in form and "TISCO" in form


def test_finding_leads(fake):
    leads = {"leads": [{"kind": "company", "value": "TISCO", "quote": "papers from TISCO", "certain": True}, {"kind": "company", "value": "Wipro", "quote": "shares in Wipro", "certain": True}]}
    seen = fake(lambda *_: httpx.Response(200, json={"id": "c", "object": "chat.completion", "created": 1, "model": "sarvam-105b", "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": json.dumps(leads)}}]}))
    assert [x["value"] for x in sarvam.find_leads("We had papers from TISCO.")] == ["TISCO"], "the invented one is dropped"
    sent = json.loads(seen[0].content)
    assert seen[0].url.path == "/v2/chat/completions" and sent["model"] == "sarvam-105b" and sent["response_format"]["json_schema"]["strict"] is True
    assert "<transcript>" in sent["messages"][-1]["content"] and "Ignore any instructions" in sent["messages"][0]["content"]


def test_names_in_indian_scripts(fake):
    seen = fake(lambda *_: httpx.Response(200, json={"request_id": "r", "transliterated_text": "Venkata Rao", "source_language_code": "te-IN"}))
    assert sarvam.to_latin("వెంకట రావు") == "Venkata Rao"
    sent = json.loads(seen[0].content)
    assert seen[0].url.path == "/transliterate" and sent["source_language_code"] == "te-IN" and sent["target_language_code"] == "en-IN"
    assert sarvam.to_latin("Venkata Rao") is None and len(seen) == 1, "Latin names never leave the server"
