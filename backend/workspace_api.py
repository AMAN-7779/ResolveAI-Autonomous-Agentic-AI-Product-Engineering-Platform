"""HTTP entry point, authentication, case transactions and follow-up reminders."""

import asyncio
import json
import hmac
import secrets
from starlette.middleware.sessions import SessionMiddleware
from starlette.responses import JSONResponse
import os
import uuid
from contextlib import asynccontextmanager, suppress
from datetime import timedelta
from typing import Annotated, Literal
from knowledge_reviews import KnowledgeReview, article_library

from fastapi import Request, Depends, FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from case_database import Article, Case, Event, ROOT, Session, initialize, now, record
from investigation_tools import ZONES, collection_report
from manage_case_workflow import act, handle_message

from account_authentication import (
    current_account,
    providers,
    configuration,
    router,
    secure,
)

ROLES = ("Requester", "Engineer", "Product owner")
DEMO = os.getenv("RELAY_DEMO_MODE", "0") == "1"
KEYS = {
    role: os.getenv("RELAY_" + role.upper().replace(" ", "_") + "_TOKEN")
    for role in ROLES
}
if DEMO:
    KEYS = {role: "demo-" + role.lower().replace(" ", "-") for role in ROLES}


def identity(request: Request, authorization: Annotated[str | None, Header()] = None):
    account = current_account(request)
    if account:
        return account["role"]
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
                    "Mira",
                    "Revisiting the failed fixed-zone assumption.",
                )
            else:
                act(db, case, "escalate", "Mira", "Automatic retry budget exhausted.")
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
                "Mira",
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


app = FastAPI(title="Mira Engineering Workspace", lifespan=lifespan)


app.include_router(router)
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("RELAY_OAUTH_STATE_SECRET") or secrets.token_hex(32),
    session_cookie="relay_oauth_state",
    max_age=600,
    https_only=secure,
    same_site="lax",
)


@app.middleware("http")
async def protect_browser_writes(request: Request, call_next):
    is_browser_write = request.cookies.get(
        "relay_account"
    ) or request.url.path.startswith("/api/auth/")
    if (
        request.method == "POST"
        and is_browser_write
        and request.headers.get("X-Relay-Request") != "workspace"
    ):
        return JSONResponse(
            {"detail": "Use the workspace form to submit this action."}, status_code=403
        )
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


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
def session_info(request: Request):
    return {
        "demo": DEMO,
        "account": current_account(request),
        "token_access": any(KEYS.values()),
        "providers": {name: bool(all(configuration(name))) for name in providers},
        "roles": list(ROLES) if DEMO else [],
        "interpreter": "Gemini configured"
        if os.getenv("GEMINI_API_KEY")
        else "Offline interpreter",
    }


@app.get("/api/cases")
def cases(role=Depends(identity)):
    with Session() as db:
        return [summary(c) for c in db.query(Case).order_by(Case.updated.desc())]


@app.get("/api/dashboard")
def dashboard(role=Depends(identity)):
    with Session() as db:
        all_cases = db.query(Case).all()
        interpretations = (
            db.query(Event).filter(Event.kind == "Interpretation").all()
        )
        recent_events = (
            db.query(Event, Case.title)
            .join(Case, Event.case_id == Case.id)
            .order_by(Event.id.desc())
            .limit(12)
            .all()
        )
        total_tokens = sum(
            int((e.detail or {}).get("tokens") or 0) for e in interpretations
        )
        latencies = [
            int((e.detail or {}).get("latency_ms") or 0)
            for e in interpretations
            if (e.detail or {}).get("latency_ms") is not None
        ]
        avg_latency = round(sum(latencies) / len(latencies)) if latencies else 0
        return {
            "counts": {
                "open_requests": sum(1 for c in all_cases if c.status != "Closed"),
                "bugs": sum(1 for c in all_cases if c.category == "Bug"),
                "feature_requests": sum(
                    1
                    for c in all_cases
                    if c.category in ("New feature", "Enhancement", "Product requirement")
                ),
                "pending_approvals": sum(
                    1
                    for c in all_cases
                    if c.status
                    in (
                        "Awaiting approval",
                        "Awaiting review",
                        "Conflict review",
                        "Configuration review",
                    )
                ),
                "investigating_escalated": sum(
                    1
                    for c in all_cases
                    if c.status
                    in (
                        "Investigating",
                        "Gathering context",
                        "Needs evidence",
                        "Escalated",
                        "Tests failed",
                        "Reopened",
                    )
                ),
                "resolved_issues": sum(1 for c in all_cases if c.status == "Closed"),
            },
            "telemetry": {
                "agent_executions": len(interpretations),
                "total_tokens": total_tokens,
                "estimated_cost_usd": round((total_tokens / 1_000_000) * 0.15, 4),
                "avg_latency_ms": avg_latency,
                "open_prd_conflicts": sum(
                    1
                    for c in all_cases
                    if c.status == "Conflict review"
                    or bool((c.context or {}).get("pending_change"))
                ),
            },
            "recent_activity": [
                {
                    "id": e.id,
                    "case_id": e.case_id,
                    "case_title": title,
                    "kind": e.kind,
                    "actor": e.actor,
                    "body": e.body,
                    "created": e.created,
                }
                for e, title in recent_events
            ],
        }


@app.get("/api/evaluations/latest")
def evaluation_report(role=Depends(identity)):
    report_file = ROOT / "docs" / "EvaluationResults.json"
    if not report_file.is_file():
        raise HTTPException(404, "Run the assignment evaluation suite to generate the first report.")
    return json.loads(report_file.read_text(encoding="utf-8"))


@app.get("/api/knowledge")
def knowledge(role=Depends(identity)):
    with Session() as db:
        return article_library(db)


class SourceReview(BaseModel):
    status: Literal["Current", "Disputed", "Outdated"]
    reason: str = Field(min_length=3, max_length=1000, pattern=r"\S")
    review_id: int = Field(ge=0)


@app.post("/api/knowledge/{article_id}/reviews")
def review_source(
    article_id: str, body: SourceReview, request: Request, role=Depends(identity)
):
    if role != "Product owner":
        raise HTTPException(403, "A product owner must review business rules.")
    with Session.begin() as db:
        article = db.query(Article).filter_by(id=article_id).with_for_update().first()
        if not article:
            raise HTTPException(404, "Unknown knowledge entry.")
        previous = (
            db.query(KnowledgeReview)
            .filter_by(article_id=article_id)
            .order_by(KnowledgeReview.id.desc())
            .first()
        )
        if (previous.id if previous else 0) != body.review_id:
            raise HTTPException(
                409, "The source review changed. Refresh the knowledge library."
            )
        account = current_account(request)
        db.add(
            KnowledgeReview(
                article_id=article_id,
                status=body.status,
                reason=body.reason.strip(),
                reviewer=account["name"] if account else role,
            )
        )
        db.flush()
        return article_library(db)


@app.get("/api/sandbox/collections")
def report(branch: str = "Pune", day: str = "2026-12-10", role=Depends(identity)):
    if branch not in ZONES:
        raise HTTPException(422, "Unknown sandbox branch.")
    with Session() as db:
        return collection_report(db, branch, day)


@app.post("/api/cases", status_code=201)
def new_case(body: Message, request: Request, role=Depends(identity)):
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
        account = current_account(request)
        author = f"{account['name']} ({role})" if account else role
        handle_message(db, case, body.message, author, body.failure_demo)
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
def followup(case_id: str, body: Followup, request: Request, role=Depends(identity)):
    with Session.begin() as db:
        case = get_case(db, case_id, body.version)
        account = current_account(request)
        author = f"{account['name']} ({role})" if account else role
        handle_message(db, case, body.message, author, body.failure_demo)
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
        "merge": "Product owner",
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
                        "Mira",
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
