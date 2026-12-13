"""Durable case records, ordered audit events, sandbox payments and reusable decisions."""

import os
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    create_engine,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import declarative_base, sessionmaker

ROOT = Path(__file__).resolve().parents[1]
from dotenv import load_dotenv

load_dotenv(ROOT / ".env")
RUNTIME = Path(os.getenv("RELAY_RUNTIME", ROOT / "runtime"))
RUNTIME.mkdir(parents=True, exist_ok=True)
DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql+psycopg://relay@127.0.0.1:55432/relay"
)
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
Session = sessionmaker(bind=engine, expire_on_commit=False)
Base = declarative_base()
Document = JSON().with_variant(JSONB, "postgresql")


def now():
    return datetime.now(timezone.utc)


class Case(Base):
    __tablename__ = "cases"
    id = Column(String(36), primary_key=True)
    title = Column(Text, nullable=False)
    category = Column(String, default="Unclassified")
    status = Column(String, default="Gathering context")
    version = Column(Integer, default=1, nullable=False)
    context = Column(Document, default=dict)
    updated = Column(DateTime(timezone=True), default=now)
    __mapper_args__ = {"version_id_col": version}


class Event(Base):
    __tablename__ = "case_events"
    id = Column(Integer, primary_key=True)
    case_id = Column(ForeignKey("cases.id"), index=True)
    kind = Column(String)
    actor = Column(String)
    body = Column(Text)
    detail = Column(Document, default=dict)
    created = Column(DateTime(timezone=True), default=now)


class Payment(Base):
    __tablename__ = "sandbox_payments"
    id = Column(String, primary_key=True)
    branch = Column(String)
    occurred = Column(String)
    amount = Column(Integer)
    status = Column(String)


class Article(Base):
    __tablename__ = "knowledge_articles"
    id = Column(String, primary_key=True)
    title = Column(Text)
    body = Column(Text)


def record(db, case, kind, actor, body, **detail):
    db.add(Event(case_id=case.id, kind=kind, actor=actor, body=body, detail=detail))
    case.updated = now()


def initialize():
    Base.metadata.create_all(engine)
    with Session.begin() as db:
        if not db.get(Payment, "PAY-102"):
            for key, branch, timestamp, amount, status in [
                ("PAY-101", "Pune", "2026-12-10T08:00:00+00:00", 95000, "Settled"),
                ("PAY-102", "Pune", "2026-12-09T18:45:00+00:00", 5000, "Settled"),
                ("PAY-103", "Pune", "2026-12-10T06:00:00+00:00", 2000, "Pending"),
                ("PAY-104", "New York", "2026-12-10T02:00:00+00:00", 800, "Settled"),
            ]:
                db.add(
                    Payment(
                        id=key,
                        branch=branch,
                        occurred=timestamp,
                        amount=amount,
                        status=status,
                    )
                )
        for key, title, body in [
            (
                "collections",
                "Collection reporting · v1",
                "Count settled payments by the local business date of the branch. Pune uses Asia/Kolkata. New York uses America/New_York.",
            ),
            (
                "calling",
                "Approved calling hours · v2",
                "In the sandbox, Standard campaigns stop at 19:00 branch time. Extended campaigns stop at 20:00. The Extended dialer currently has a 19:00 setting.",
            ),
            (
                "notes",
                "Call notes · v1",
                "The sandbox supports manual notes. Transcript availability and time-saving targets must be confirmed with the requester.",
            ),
        ]:
            if not db.get(Article, key):
                db.add(Article(id=key, title=title, body=body))
