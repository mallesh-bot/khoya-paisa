"""API routes only. Decisions live in core/, Sarvam calls in sarvam.py, storage in store.py."""
import asyncio
import logging
import secrets
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from time import monotonic
from typing import Annotated, Literal

from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, Header, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, StringConstraints
from sqlmodel import select

from . import sample, sarvam
from .core.rules import evaluate
from .docs.forms import DRAFTS, available_drafts, make_draft
from .errors import AppError
from .images import MAX_BYTES, clean_image, is_soft
from .schemas import KEPT_ONLY, SCHEMAS, TYPES, fields_for
from .store import CaseRow, DocumentRow, FieldRow, LeadRow, Store, TurnRow, hash_token, now

CONSENT_VERSION = "2026-12-25"
MAX_DOCUMENTS = 20
WEB = Path(__file__).resolve().parents[2] / "frontend" / "dist"
log = logging.getLogger("khoya")
store = Store()


@asynccontextmanager
async def lifespan(_):
    store.stop_unfinished_reading()

    async def tidy():
        while True:
            await asyncio.to_thread(store.delete_expired)
            await asyncio.sleep(600)

    task = asyncio.create_task(tidy())
    yield
    task.cancel()


app = FastAPI(title="Khoya Paisa", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


# ---------- errors and headers ----------

@app.exception_handler(AppError)
def app_error(_, error: AppError):
    log.warning("app error %s", error.code)  # codes only, never names or numbers
    return JSONResponse({"error": {"code": error.code, "message": error.message, "retryable": error.retryable}}, error.status)


@app.exception_handler(RequestValidationError)
def bad_request(_, __):
    return JSONResponse({"error": {"code": "BAD_REQUEST", "message": "Something in this form isn't right. Please check it.", "retryable": False}}, 422)


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "microphone=(self), camera=(self), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; font-src 'self' data:; frame-ancestors 'none'; base-uri 'none'")
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


# ---------- access ----------

_recent = defaultdict(deque)


def limit(request: Request, name, most, seconds=3600):
    """shortcut: counts in memory, so it resets on restart; use a shared store with more than one server."""
    seen = _recent[(name, request.client.host if request.client else "?")]
    while seen and monotonic() - seen[0] > seconds:
        seen.popleft()
    if len(seen) >= most:
        raise AppError("TOO_MANY", "Too many tries from this connection. Please wait a little.", 429, True)
    seen.append(monotonic())


def get_session():
    with store.session() as session:
        yield session


Db = Annotated[object, Depends(get_session)]
Token = Annotated[str, Header(alias="X-Case-Token")]
NOT_FOUND = ("CASE_NOT_FOUND", "We can't find this case. It may have been deleted after 24 hours.", 404)


def open_case(session, case_id, token):
    case = session.get(CaseRow, case_id)
    if not case or case.expires_at < now() or not secrets.compare_digest(case.token_hash, hash_token(token)):
        raise AppError(*NOT_FOUND)
    return case


def case_from_path(case_id: str, session: Db, token: Token):
    return open_case(session, case_id, token)


OpenCase = Annotated[CaseRow, Depends(case_from_path)]


def owned(session, row, row_id, token):
    found = session.get(row, row_id)
    if not found:
        raise AppError(*NOT_FOUND)
    return found, open_case(session, found.case_id, token)


# ---------- reading a case ----------

def load(session, case):
    documents = session.exec(select(DocumentRow).where(DocumentRow.case_id == case.id).order_by(DocumentRow.created_at)).all()
    fields = defaultdict(dict)
    for f in session.exec(select(FieldRow).where(FieldRow.case_id == case.id)).all():
        fields[f.document_id][f.name] = {"id": f.id, "value": f.value_confirmed if f.confirmed else f.value_read, "read": f.value_read, "latin": f.latin,
                                         "confirmed": f.confirmed, "confidence": f.confidence, "bbox": f.bbox}
    return {
        "facts": case.facts, "heirs": case.heirs, "attached": case.attached, "reviews": case.reviews,
        "documents": [{"id": d.id, "type": d.type, "side": d.side, "role": d.role, "status": d.status, "error": d.error, "has_image": d.has_image,
                       "paper": d.paper, "fields": {k: fields[d.id][k] for k in fields_for(d.type, d.side) if k in fields[d.id]}} for d in documents],
    }


def view(session, case):
    data = load(session, case)
    result = evaluate(data)
    turns = session.exec(select(TurnRow).where(TurnRow.case_id == case.id).order_by(TurnRow.created_at)).all()
    leads = session.exec(select(LeadRow).where(LeadRow.case_id == case.id)).all()
    used = {d["paper"] for d in data["documents"]}
    return {
        "id": case.id, "language": case.language, "is_sample": case.is_sample, "expires_at": case.expires_at.isoformat(), **data, **result,
        "turns": [{"id": t.id, "question_id": t.question_id, "transcript": t.transcript} for t in turns],
        "leads": [{"id": x.id, "turn_id": x.turn_id, "kind": x.kind, "value": x.value, "quote": x.quote, "certain": x.certain, "status": x.status,
                   "today": sarvam.OLD_COMPANIES.get(x.value)} for x in leads],
        "sample_papers": [{"paper": p["paper"], "type": p["type"], "side": p["side"], "role": p["role"]} for p in sample.FAMILY["extra"] if p["paper"] not in used] if case.is_sample else [],
        "drafts": [{"code": c, "name": DRAFTS[c][0]} for c in available_drafts(data, result)],
    }


# ---------- cases ----------

Answer = Literal["yes", "no", "unknown"] | None


class Estimate(BaseModel, extra="forbid"):
    """Answers from the "Is it worth claiming?" screen, so nobody is asked twice."""
    shares_changed: Answer = None
    traded: Answer = None
    price_paise: int | None = Field(None, gt=0, le=10**11)


class NewCase(BaseModel):
    language: Literal[tuple(sarvam.LANGUAGES)] = "en"
    consent: Literal[True]
    consent_version: Literal["2026-12-25"]
    estimate: Estimate = Estimate()


def create(session, **values):
    token = secrets.token_urlsafe(32)
    case = CaseRow(token_hash=hash_token(token), consent_version=CONSENT_VERSION, **values)
    session.add(case)
    session.commit()
    return case, token


@app.post("/api/cases", status_code=201)
def new_case(body: NewCase, request: Request, session: Db):
    limit(request, "case", 20)
    case, token = create(session, language=body.language, facts=body.estimate.model_dump(exclude_none=True))
    return {"id": case.id, "token": token}


@app.post("/api/sample", status_code=201)
def new_sample(request: Request, session: Db, language: Literal[tuple(sarvam.LANGUAGES)] = "en"):
    """A private copy of the fictional family, so every visitor can fix it themselves. Never calls Sarvam."""
    limit(request, "sample", 60)
    facts = {**sample.FAMILY["facts"], "price_date": (date.today() - timedelta(days=1)).isoformat()}
    case, token = create(session, language=language, is_sample=True, facts=facts, heirs=sample.FAMILY["heirs"])
    for paper in sample.FAMILY["documents"]:
        add_sample_paper(session, case, paper)
    return {"id": case.id, "token": token}


def add_sample_paper(session, case, paper):
    document = DocumentRow(case_id=case.id, type=paper["type"], side=paper["side"], role=paper["role"], paper=paper["paper"], status="done")
    session.add(document)
    for name, f in paper["fields"].items():
        session.add(FieldRow(case_id=case.id, document_id=document.id, name=name, value_read=f["read"], value_confirmed=f["read"] if f["confirmed"] else None,
                             confidence=f["confidence"], confirmed=f["confirmed"], bbox=sample.BOXES.get(paper["paper"], {}).get(name)))
    session.commit()


@app.post("/api/cases/{case_id}/sample-papers/{paper}", status_code=201)
def use_sample_paper(paper: str, case: OpenCase, session: Db):
    found = next((p for p in sample.FAMILY["extra"] if p["paper"] == paper), None)
    already = session.exec(select(DocumentRow).where(DocumentRow.case_id == case.id, DocumentRow.paper == paper)).first()
    if not case.is_sample or not found:
        raise AppError(*NOT_FOUND)
    if not already:
        add_sample_paper(session, case, found)
    return view(session, case)


@app.get("/api/cases/{case_id}")
def get_case(case: OpenCase, session: Db):
    return view(session, case)


@app.delete("/api/cases/{case_id}", status_code=204)
def delete_case(case: OpenCase, session: Db):
    store.delete_case(session, case)


Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class Facts(Estimate):
    owner_alive: Answer = None
    signature_changed: Answer = None
    joint_holder_alive: Answer = None
    nominee: Answer = None
    dispute: Answer = None
    certificate_lost: Answer = None
    minor_heir: Answer = None
    foreign: Answer = None
    name_changed_by_marriage: Answer = None
    company_changed: Answer = None
    shares_now: int | None = Field(None, gt=0, lt=10**9)
    heirs_complete: Answer = None
    location: Literal["company", "iepf", "unknown"] | None = None
    succession_paper: Literal["none", "will", "legal_heirship", "succession_certificate", "probate", "letter_of_administration", "court_decree", "family_settlement", "unknown"] | None = None
    price_date: date | None = None
    exchange: Literal["NSE", "BSE"] | None = None


@app.put("/api/cases/{case_id}/facts")
def put_facts(body: Facts, case: OpenCase, session: Db):
    if body.price_date and body.price_date > date.today():
        raise AppError("DATE_IN_FUTURE", "The price date can't be in the future.", 422)
    case.facts = body.model_dump(mode="json", exclude_none=True)
    session.add(case)
    session.commit()
    return view(session, case)


class Heir(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
    age: int | None = Field(None, ge=0, le=120)
    relation: Literal["spouse", "child", "parent", "parent_in_law", "sibling", "grandchild", "other"]
    address: Short = ""
    is_claimant: bool = False


@app.put("/api/cases/{case_id}/heirs")
def put_heirs(body: Annotated[list[Heir], Field(max_length=15)], case: OpenCase, session: Db):
    if sum(h.is_claimant for h in body) > 1:
        raise AppError("ONE_CLAIMANT", "Please choose one person to receive the shares.", 422)
    case.heirs = [h.model_dump() for h in body]
    session.add(case)
    session.commit()
    return view(session, case)


ATTACHABLE = Literal["client_master_list", "relationship_proof", "succession_document", "bank_attestation", "company_checked"]


class Attached(BaseModel):
    paper: ATTACHABLE
    on: bool


@app.put("/api/cases/{case_id}/attached")
def put_attached(body: Attached, case: OpenCase, session: Db):
    case.attached = sorted((set(case.attached) | {body.paper}) if body.on else (set(case.attached) - {body.paper}))
    session.add(case)
    session.commit()
    return view(session, case)


class Review(BaseModel):
    subject: Annotated[str, StringConstraints(max_length=120)]
    decision: Literal["same", "different"]


@app.post("/api/cases/{case_id}/reviews")
def post_review(body: Review, case: OpenCase, session: Db):
    asked = {i["key"].split(":", 1)[1] for i in evaluate(load(session, case))["items"] if i["code"] in ("R05", "R06") and i.get("name_class") == "UNSURE"}
    if body.subject not in asked:
        raise AppError("NOTHING_TO_REVIEW", "This question has already been settled.", 409)
    case.reviews = {**case.reviews, body.subject: body.decision}
    session.add(case)
    session.commit()
    return view(session, case)


# ---------- papers ----------

@app.post("/api/cases/{case_id}/documents", status_code=201)
def add_document(request: Request, tasks: BackgroundTasks, case: OpenCase, session: Db, file: Annotated[UploadFile, File()], type: Annotated[str, Form()],
                 side: Annotated[Literal["front", "back"], Form()] = "front", role: Annotated[Literal["holder", "claimant", "heir"], Form()] = "holder",
                 language: Annotated[str, Form(max_length=3)] = "en"):
    limit(request, "document", 60)
    if type not in TYPES or (side == "back" and type != "share_certificate"):
        raise AppError("BAD_REQUEST", "Please choose what kind of paper this is.", 422)
    if case.is_sample:
        raise AppError("SAMPLE_ONLY", "This is the sample family. Start your own case to add real papers.", 409)
    if len(session.exec(select(DocumentRow.id).where(DocumentRow.case_id == case.id)).all()) >= MAX_DOCUMENTS:
        raise AppError("TOO_MANY_PAPERS", "A case can hold 20 papers.", 409)
    image = clean_image(file.file.read(MAX_BYTES + 1))
    for old in session.exec(select(DocumentRow).where(DocumentRow.case_id == case.id, DocumentRow.type == type, DocumentRow.side == side, DocumentRow.role == role)).all():
        store.delete_document(session, old)  # a new photo of the same paper replaces the old one

    readable = (type, side) in SCHEMAS
    keep_image = type != "aadhaar"  # Aadhaar pictures are read once and never stored
    document = DocumentRow(case_id=case.id, type=type, side=side, role=role, has_image=keep_image, status="done" if type in KEPT_ONLY else "reading")
    if keep_image:
        store.save_file(document.id, image)
    session.add(document)
    for name in fields_for(type, side):
        session.add(FieldRow(case_id=case.id, document_id=document.id, name=name))
    session.commit()
    if readable:
        tasks.add_task(read_in_background, document.id, image, type, side, language)
    return view(session, case)


def read_in_background(document_id, image, kind, side, language):
    found, error = {}, None
    try:
        found = sarvam.read_document(image, kind, side, language)
        if is_soft(image):  # below 0.8 the app asks the family to check each detail by itself
            found = {name: {**got, "confidence": min(got["confidence"], 0.79)} for name, got in found.items()}
    except AppError as failure:
        error = failure.code
    except Exception:
        log.exception("reading failed")
        error = "AI_FAILED"
    with store.session() as session:
        document = session.get(DocumentRow, document_id)
        if not document:
            return  # deleted while we were reading
        document.status, document.error = ("typing", error) if error else ("done", None)
        for row in session.exec(select(FieldRow).where(FieldRow.document_id == document_id)).all():
            got = found.get(row.name)
            if got and not row.confirmed:
                row.value_read, row.confidence, row.bbox = got["value"], got["confidence"], got["bbox"]
                session.add(row)
        session.add(document)
        session.commit()


@app.delete("/api/documents/{document_id}")
def remove_document(document_id: str, session: Db, token: Token):
    document, case = owned(session, DocumentRow, document_id, token)
    store.delete_document(session, document)
    return view(session, case)


@app.get("/api/documents/{document_id}/image")
def get_image(document_id: str, session: Db, token: Token):
    document, _ = owned(session, DocumentRow, document_id, token)
    if document.paper:
        return FileResponse(sample.FOLDER / f"{Path(document.paper).name}.jpg", media_type="image/jpeg")
    image = store.read_file(document.id) if document.has_image else None
    if image is None:
        raise AppError("NO_IMAGE", "This picture was not kept.", 404)
    return Response(image, media_type="image/jpeg")


class Range(BaseModel, extra="forbid"):
    from_: Annotated[str, Field(alias="from", pattern=r"^\d{1,15}$")]
    to: Annotated[str, Field(pattern=r"^\d{1,15}$")]


class Transfer(BaseModel):
    date: Short = ""
    new_holder_name: Short = ""
    new_folio_number: Short = ""


class FieldEdit(BaseModel):
    value: list[Range] | list[Transfer] | list[Short] | int | Short | None


def clean_value(name, value):
    if name == "number_of_shares":
        if not isinstance(value, int) or not 0 < value < 10**9:
            raise AppError("NOT_A_NUMBER", "Please enter the number of shares.", 422)
        return value
    if name in ("distinctive_ranges", "transfers", "joint_holder_names"):
        rows = value if isinstance(value, list) else []
        shape = {"distinctive_ranges": Range, "transfers": Transfer}.get(name, str)
        if len(rows) > 30 or not all(isinstance(r, shape) for r in rows):
            raise AppError("BAD_REQUEST", "Please check these rows.", 422)
        return [r if isinstance(r, str) else r.model_dump(by_alias=True) for r in rows]
    if value is not None and not isinstance(value, str):
        value = str(value)
    return value or None


@app.patch("/api/fields/{field_id}")
def edit_field(field_id: str, body: FieldEdit, session: Db, token: Token):
    """Confirming a value is the only way it can reach a form."""
    row, case = owned(session, FieldRow, field_id, token)
    value = clean_value(row.name, body.value)
    kind = session.get(DocumentRow, row.document_id).type
    if kind == "aadhaar" and row.name == "id_number" and value:
        value = "XXXX XXXX " + "".join(c for c in value if c.isdigit())[-4:]
    if kind == "pan" and row.name == "id_number" and value:
        value = value.upper().replace(" ", "")
    row.value_confirmed, row.confirmed, row.latin = value, True, None
    if row.name in ("holder_name", "name", "relative_name") and value:
        try:
            row.latin = sarvam.to_latin(value)
        except AppError as error:
            raise AppError("TYPE_IN_ENGLISH", "Please type this name in English letters.", 422) from error
    session.add(row)
    session.commit()
    return view(session, case)


# ---------- memory interview ----------

QUESTIONS = Literal["Q1", "Q2", "Q3", "Q4", "Q5"]


@app.post("/api/cases/{case_id}/turns", status_code=201)
def add_turn(request: Request, case: OpenCase, session: Db, question_id: Annotated[QUESTIONS, Form()], language: Annotated[str, Form(max_length=3)] = "en",
             audio: Annotated[UploadFile | None, File()] = None, text: Annotated[str | None, Form(max_length=3000)] = None):
    """The recording is used once and never saved. Only the words are kept."""
    limit(request, "turn", 60)
    if audio:
        data = audio.file.read(5 * 1024 * 1024 + 1)
        if len(data) > 5 * 1024 * 1024:
            raise AppError("FILE_TOO_LARGE", "This recording is too long. Please keep it under half a minute.", 413)
        text = sarvam.transcribe(data, "answer.mp4" if "mp4" in (audio.content_type or "") else "answer.webm", language)
    text = (text or "").strip()
    if not text:
        raise AppError("NO_SPEECH", "I couldn't hear you. Please try again.", 422, True)
    try:
        leads, note = sarvam.find_leads(text), None
    except AppError as error:
        leads, note = [], error.code  # the words are still worth keeping
    turn = TurnRow(case_id=case.id, question_id=question_id, transcript=text)
    session.add(turn)
    for x in leads:
        session.add(LeadRow(case_id=case.id, turn_id=turn.id, kind=x["kind"], value=str(x["value"])[:200], quote=str(x["quote"])[:500], certain=bool(x.get("certain"))))
    session.commit()
    return {**view(session, case), "note": note}


@app.delete("/api/turns/{turn_id}")
def remove_turn(turn_id: str, session: Db, token: Token):
    turn, case = owned(session, TurnRow, turn_id, token)
    for lead in session.exec(select(LeadRow).where(LeadRow.turn_id == turn_id)).all():
        session.delete(lead)
    session.delete(turn)
    session.commit()
    return view(session, case)


class LeadEdit(BaseModel):
    status: Literal["kept", "dismissed"]


@app.patch("/api/leads/{lead_id}")
def edit_lead(lead_id: str, body: LeadEdit, session: Db, token: Token):
    lead, case = owned(session, LeadRow, lead_id, token)
    lead.status = body.status
    session.add(lead)
    session.commit()
    return view(session, case)


# ---------- claim file ----------

WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@app.get("/api/cases/{case_id}/drafts/{code}")
def get_draft(code: str, case: OpenCase, session: Db):
    """Made fresh each time, so a draft can never be out of date."""
    data = load(session, case)
    result = evaluate(data)
    if code not in available_drafts(data, result):
        raise AppError("NOT_READY", "There are still things to fix before this paper can be made.", 409)
    return Response(make_draft(code, data, result, is_sample=case.is_sample), media_type=WORD,
                    headers={"Content-Disposition": f'attachment; filename="{code}-{DRAFTS[code][1]}.docx"'})


@app.get("/api/health")
def health():
    return {"ok": True, "ai": sarvam.ready()}


# ---------- website ----------

@app.get("/{path:path}", include_in_schema=False)
def website(path: str):
    if path.startswith("api/"):
        raise AppError("NOT_FOUND", "There is nothing here.", 404)
    file = (WEB / path).resolve()
    if path and file.is_file() and file.is_relative_to(WEB.resolve()):
        return FileResponse(file, headers={"Cache-Control": "public, max-age=31536000, immutable"} if "assets/" in path else None)
    if not (WEB / "index.html").exists():
        return JSONResponse({"error": {"code": "NOT_BUILT", "message": "Run `npm run build` in the frontend folder first.", "retryable": False}}, 503)
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})
