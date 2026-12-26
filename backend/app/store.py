"""Database rows and encrypted files. Everything a family gives us can be deleted in one call."""
import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.fernet import Fernet
from sqlalchemy import JSON, Column, event
from sqlalchemy.pool import StaticPool
from sqlmodel import Field, Session, SQLModel, create_engine, delete, select

DATA = Path(os.environ.get("KP_DATA", Path(__file__).resolve().parents[1] / "data"))
KEEP_FOR = timedelta(hours=24)


def now():
    return datetime.now(timezone.utc)


def new_id():
    return secrets.token_urlsafe(9)


class CaseRow(SQLModel, table=True):
    __tablename__ = "cases"
    id: str = Field(default_factory=new_id, primary_key=True)
    token_hash: str
    language: str = "en"
    is_sample: bool = False
    facts: dict = Field(default_factory=dict, sa_column=Column(JSON))
    heirs: list = Field(default_factory=list, sa_column=Column(JSON))
    attached: list = Field(default_factory=list, sa_column=Column(JSON))
    reviews: dict = Field(default_factory=dict, sa_column=Column(JSON))
    consent_version: str
    consented_at: datetime = Field(default_factory=now)
    expires_at: datetime = Field(default_factory=lambda: now() + KEEP_FOR)


class DocumentRow(SQLModel, table=True):
    __tablename__ = "documents"
    id: str = Field(default_factory=new_id, primary_key=True)
    case_id: str = Field(index=True)
    type: str
    side: str = "front"
    role: str = "holder"
    paper: str | None = None  # set only for sample papers
    has_image: bool = True
    status: str = "reading"  # reading, done, typing
    error: str | None = None
    created_at: datetime = Field(default_factory=now)


class FieldRow(SQLModel, table=True):
    __tablename__ = "fields"
    id: str = Field(default_factory=new_id, primary_key=True)
    case_id: str = Field(index=True)
    document_id: str = Field(index=True)
    name: str
    value_read: object = Field(default=None, sa_column=Column(JSON))
    value_confirmed: object = Field(default=None, sa_column=Column(JSON))
    latin: str | None = None
    confidence: float = 0
    bbox: list | None = Field(default=None, sa_column=Column(JSON))
    confirmed: bool = False


class TurnRow(SQLModel, table=True):
    __tablename__ = "turns"
    id: str = Field(default_factory=new_id, primary_key=True)
    case_id: str = Field(index=True)
    question_id: str
    transcript: str
    created_at: datetime = Field(default_factory=now)


class LeadRow(SQLModel, table=True):
    __tablename__ = "leads"
    id: str = Field(default_factory=new_id, primary_key=True)
    case_id: str = Field(index=True)
    turn_id: str
    kind: str
    value: str
    quote: str
    certain: bool = True
    status: str = "new"


ROWS = (LeadRow, TurnRow, FieldRow, DocumentRow)


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Store:
    def __init__(self, folder=DATA, in_memory=False):
        self.files = Path(folder) / "files"
        self.files.mkdir(parents=True, exist_ok=True)
        if in_memory:
            self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        else:
            self.engine = create_engine(f"sqlite:///{Path(folder) / 'khoya.db'}", connect_args={"check_same_thread": False, "timeout": 15})
        # Deleted rows are overwritten with zeros, so nothing can be recovered from the database file.
        event.listen(self.engine, "connect", lambda c, _: c.execute("PRAGMA secure_delete=ON"))
        SQLModel.metadata.create_all(self.engine)
        self.box = Fernet(self._key(Path(folder)))

    @staticmethod
    def _key(folder):
        if os.environ.get("KP_KEY"):
            return os.environ["KP_KEY"].translate(str.maketrans("+/", "-_")).encode()  # hosts make keys in ordinary base64
        path = folder / "dev.key"  # local development only; production sets KP_KEY
        if not path.exists():
            path.write_bytes(Fernet.generate_key())
        return path.read_bytes()

    def session(self):
        return Session(self.engine, expire_on_commit=False)

    def _path(self, document_id):
        return self.files / hashlib.sha256(document_id.encode()).hexdigest()

    def save_file(self, document_id, data):
        self._path(document_id).write_bytes(self.box.encrypt(data))

    def read_file(self, document_id):
        path = self._path(document_id)
        return self.box.decrypt(path.read_bytes()) if path.exists() else None

    def delete_document(self, session, document):
        session.exec(delete(FieldRow).where(FieldRow.document_id == document.id))
        session.delete(document)
        session.commit()
        self._path(document.id).unlink(missing_ok=True)

    def delete_case(self, session, case):
        documents = session.exec(select(DocumentRow.id).where(DocumentRow.case_id == case.id)).all()
        for row in ROWS:
            session.exec(delete(row).where(row.case_id == case.id))
        session.delete(case)
        session.commit()
        for document_id in documents:
            self._path(document_id).unlink(missing_ok=True)

    def delete_expired(self):
        with self.session() as session:
            for case in session.exec(select(CaseRow).where(CaseRow.expires_at < now())).all():
                self.delete_case(session, case)

    def stop_unfinished_reading(self):
        """After a restart, no job is still running. Let people type instead."""
        with self.session() as session:
            for document in session.exec(select(DocumentRow).where(DocumentRow.status == "reading")).all():
                document.status, document.error = "typing", "READING_STOPPED"
                session.add(document)
            session.commit()
