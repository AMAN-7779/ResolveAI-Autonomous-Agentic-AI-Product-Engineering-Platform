"""HTTP entry point, authentication, case transactions and follow-up reminders."""

import asyncio
import hmac
import os
import uuid
from contextlib import asynccontextmanager, suppress
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from case_database import Article, Case, Event, ROOT, Session, initialize, now, record
from investigation_tools import ZONES, collection_report
from manage_case_workflow import act, handle_message

ROLES = ("Requester", "Engineer", "Product owner")
DEMO = os.getenv("RELAY_DEMO_MODE", "0") == "1"
KEYS = {
    role: os.getenv("RELAY_" + role.upper().replace(" ", "_") + "_TOKEN")
    for role in ROLES
}
if DEMO:
    KEYS = {role: "demo-" + role.lower().replace(" ", "-") for role in ROLES}


def identity(authorization: Annotated[str | None, Header()] = None):
    supplied = (authorization or "").removeprefix("Bearer ")
    for role, key in KEYS.items():
        if key and hmac.compare_digest(key, supplied):
            return role
    raise HTTPException(401, "Enter a valid workspace access token.")


def send_reminders():
    with Session.begin() as db:
        failed = (
            db.query(Case)
            .filter(
                Case.status == "Tests failed",
                Case.updated < now() - timedelta(minutes=1),
            )
            .with_for_update(skip_locked=True)
            .all()
        )
        for case in failed:
            if case.context.get("attempt", 0) < 2:
                act(
                    db,
                    case,
                    "retry",
                    "Relay",
                    "Revisiting the failed fixed-zone assumption.",
                )
            else:
                act(db, case, "escalate", "Relay", "Automatic retry budget exhausted.")
        pending = (
            db.query(Case)
            .filter(
                Case.status.in_(
                    [
                        "Awaiting approval",
                        "Awaiting review",
                        "Configuration review",
                        "Needs evidence",
                        "Gathering context",
                        "In delivery",
                        "Awaiting confirmation",
                        "Conflict review",
                        "Escalated",
                    ]
                ),
                Case.updated < now() - timedelta(hours=24),
            )
            .with_for_update(skip_locked=True)
            .all()
        )
        for case in pending:
            record(
                db,
                case,
                "Follow-up",
                "Relay",
                "This case needs attention: "
                + case.status
                + ". Please review its open action.",
            )


async def follow_up_loop():
    while True:
        await asyncio.sleep(300)
        try:
            await asyncio.to_thread(send_reminders)
        except Exception:
            import logging

            logging.exception("Follow-up scan failed; will retry on next scan")


@asynccontextmanager
async def lifespan(app):
    initialize()
    task = asyncio.create_task(follow_up_loop())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="Relay Engineering Workspace", lifespan=lifespan)


class Message(BaseModel):
    message: str = Field(min_length=1, max_length=4000, pattern=r"\S")
    failure_demo: bool = False


class Followup(Message):
    version: int


class Action(BaseModel):
    action: str
    note: str = Field(default="", max_length=2000)
    version: int


def summary(case):
    return {
        k: getattr(case, k)
        for k in ("id", "title", "status", "category", "version", "updated")
    }


def details(db, case):
    events = db.query(Event).filter_by(case_id=case.id).order_by(Event.id).all()
    return {
        **summary(case),
        "context": case.context,
        "events": [
            {
                k: getattr(e, k)
                for k in ("id", "kind", "actor", "body", "detail", "created")
            }
            for e in events
        ],
    }


@app.get("/api/session")
def session_info():
    return {
        "demo": DEMO,
        "roles": list(ROLES) if DEMO else [],
        "interpreter": "Model connected"
        if os.getenv("OPENAI_API_KEY")
        else "Offline interpreter",
    }


@app.get("/api/cases")
def cases(role=Depends(identity)):
    with Session() as db:
        return [summary(c) for c in db.query(Case).order_by(Case.updated.desc())]


@app.get("/api/knowledge")
def knowledge(role=Depends(identity)):
    with Session() as db:
        return [
            {"id": a.id, "title": a.title, "body": a.body}
            for a in db.query(Article).order_by(Article.title)
        ]


@app.get("/api/sandbox/collections")
def report(branch: str = "Pune", day: str = "2026-12-10", role=Depends(identity)):
    if branch not in ZONES:
        raise HTTPException(422, "Unknown sandbox branch.")
    with Session() as db:
        return collection_report(db, branch, day)


@app.post("/api/cases", status_code=201)
def new_case(body: Message, role=Depends(identity)):
    with Session.begin() as db:
        case = Case(
            id=str(uuid.uuid4()),
            title=body.message.strip()[:100],
            context={},
            category="Unclassified",
            status="Gathering context",
        )
        db.add(case)
        db.flush()
        handle_message(db, case, body.message, role, body.failure_demo)
        db.flush()
        return details(db, case)


def get_case(db, case_id, version=None):
    query = db.query(Case).filter_by(id=case_id)
    case = (query.with_for_update() if version is not None else query).first()
    if not case:
        raise HTTPException(404, "Case not found.")
    if version is not None and case.version != version:
        raise HTTPException(409, "Case changed. Reopen it for the latest update.")
    return case


@app.get("/api/cases/{case_id}")
def case_detail(case_id: str, role=Depends(identity)):
    with Session() as db:
        return details(db, get_case(db, case_id))


@app.post("/api/cases/{case_id}/messages")
def followup(case_id: str, body: Followup, role=Depends(identity)):
    with Session.begin() as db:
        case = get_case(db, case_id, body.version)
        handle_message(db, case, body.message, role, body.failure_demo)
        db.flush()
        return details(db, case)


@app.post("/api/cases/{case_id}/actions")
def action(case_id: str, body: Action, role=Depends(identity)):
    permitted = {
        "align_cutoff": "Engineer",
        "apply": "Engineer",
        "finish_ticket": "Engineer",
        "approve": "Product owner",
        "adopt": "Product owner",
        "keep": "Product owner",
    }
    if body.action in permitted and role != permitted[body.action]:
        raise HTTPException(403, permitted[body.action] + " approval is required.")
    if body.action == "finish_ticket" and not body.note.strip():
        raise HTTPException(422, "Include evidence that this ticket was completed.")
    with Session.begin() as db:
        case = get_case(db, case_id, body.version)
        try:
            act(db, case, body.action, role, body.note)
            for linked in db.query(Case).filter_by(status="Linked").all():
                if linked.context.get("linked_case") == case.id:
                    record(
                        db,
                        linked,
                        "Follow-up",
                        "Relay",
                        "Linked investigation updated: " + case.status,
                        source=case.id,
                    )
                    if case.status == "Closed":
                        linked.status = "Awaiting confirmation"
        except (ValueError, RuntimeError) as error:
            raise HTTPException(409, str(error)) from error
        db.flush()
        return details(db, case)


dist = ROOT / "frontend" / "dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="workspace")
