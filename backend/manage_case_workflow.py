"""Case state transitions. Evidence and approval rules stay outside the language model."""

import copy
import subprocess
import re

from knowledge_reviews import article_library
from investigate_message_delivery import investigate_delivery
from sandbox.campaign_calling_rules import inspect_call
from case_database import Article, Case, Event, record
from interpret_case_message import interpret
from investigation_tools import collection_report, prepare_review, validate_review, git

QUESTIONS = {
    "problem": "What task takes too long today, and what happens during that task?",
    "users": "Who does this work, and who relies on its result?",
    "goal": "What measurable change would make this successful? Include a baseline and target if known.",
}


def reply(db, case, body):
    record(db, case, "Response", "Mira", body)


def classify(db, case, category, reason):
    if case.category != category:
        record(
            db,
            case,
            "Decision",
            "Mira",
            reason,
            previous=case.category,
            classification=category,
        )
        case.category = category


def product_draft(db, case, ctx):
    for field, question in QUESTIONS.items():
        if not ctx.get(field):
            ctx["awaiting"] = field
            reply(db, case, question)
            return
    ctx.pop("awaiting", None)
    revisions = ctx.setdefault("requirements", [])
    notes = bool(re.search(r"notes|summary|summaries", ctx["problem"], re.I))
    draft = {
        "revision": len(revisions) + 1,
        "problem": ctx["problem"],
        "users": ctx["users"],
        "business_impact": f"Improves operational efficiency for {ctx['users']} toward target: {ctx['goal']}",
        "success metric": ctx["goal"],
        "scope": ctx.get("change")
        or (
            "Generate an editable call-note draft. Save after agent approval."
            if notes
            else ctx["problem"]
        ),
        "alternative": "Pilot a structured note template."
        if notes
        else "Pilot a manual process change with the same users.",
        "dependencies": "Confirm access to call transcripts and supported languages."
        if notes
        else "Confirm data access and delivery owner.",
        "edge_cases": "Missing or low-quality call transcripts fall back to manual entry; regional language mix requires owner sign-off."
        if notes
        else "Unavailable upstream data falls back to manual workflow; confirm edge-case owner before build.",
        "acceptance": "Agent can edit and save a draft. Manual notes remain available if a transcript is missing."
        if notes
        else "Demonstrate the agreed task with an affected user and measure the stated goal.",
        "approval": "Pending",
    }
    if ctx.get("change"):
        draft["acceptance"] = (
            "Demonstrate the revised behavior with the product owner: " + ctx["change"]
        )
    revisions.append(draft)
    case.status = "Awaiting approval"
    record(
        db,
        case,
        "PRD",
        "Mira",
        "Product requirements ready for stakeholder review.",
        **draft,
    )
    reply(
        db,
        case,
        "Review the proposed scope, acceptance criteria and remaining dependencies. Approve this version or describe a change.",
    )


def investigate_collections(db, case, ctx):
    if not ctx.get("branch") or not ctx.get("day"):
        missing = [
            name
            for field, name in [
                ("branch", "branch"),
                ("day", "business date (YYYY-MM-DD)"),
            ]
            if not ctx.get(field)
        ]
        reply(
            db,
            case,
            "Which "
            + " and ".join(missing)
            + " should I compare against the settled-payment report?",
        )
        return
    report = collection_report(db, ctx["branch"], ctx["day"])
    ctx["report"] = report
    record(
        db,
        case,
        "Evidence",
        "Payment ledger",
        "Compared settled payment IDs using the branch reporting rule.",
        **report,
    )
    if not report["payments"] or report["dashboard"] == report["finance"]:
        case.status = "Needs evidence"
        reply(
            db,
            case,
            "I could not reproduce a difference with these filters. Which reference total or example payment differs?",
        )
        return
    classify(
        db,
        case,
        "Bug",
        "A settled payment is grouped under a different business date by the dashboard.",
    )
    # Compare structured incident identities only after reproducing the mismatch.
    for other in (
        db.query(Case).filter(Case.id != case.id, Case.category == "Bug").all()
    ):
        prior = other.context or {}
        if (
            not ctx.get("failure_demo")
            and other.status != "Closed"
            and all(prior.get(k) == ctx.get(k) for k in ("branch", "day"))
        ):
            ctx["linked_case"] = other.id
            classify(
                db,
                case,
                "Duplicate",
                "An open investigation has the same branch, date and reproduced discrepancy.",
            )
            case.status = "Linked"
            reply(
                db,
                case,
                "Follow the linked investigation for the fix and verification.",
            )
            return
    propose(db, case, ctx, "single_zone" if ctx.get("failure_demo") else "branch_zone")


def propose(db, case, ctx, strategy):
    attempt = ctx.get("attempt", 0) + 1
    ctx["attempt"] = attempt
    try:
        review = prepare_review(case.id, attempt, strategy)
    except (OSError, RuntimeError, TimeoutError, subprocess.TimeoutExpired) as error:
        case.status = "Escalated"
        record(
            db,
            case,
            "Blocker",
            "Sandbox",
            "Could not prepare a review.",
            error=str(error),
        )
        return
    ctx["review"] = review
    record(
        db,
        case,
        "Reproduction",
        "Sandbox",
        "Original source and baseline regression output.",
        source=review["original_source"],
        output=review["baseline_output"],
    )
    record(
        db,
        case,
        "Test run",
        "Sandbox",
        "Regression suite passed." if review["passed"] else "Regression suite failed.",
        **review,
    )
    if review["passed"]:
        case.status = "Awaiting review"
        record(
            db,
            case,
            "Pull request",
            "Mira",
            f"Local review #{attempt}: apply the branch's business date.",
            commit=review["commit"],
            diff=review["diff"],
        )
        reply(
            db,
            case,
            "The candidate passes the Pune and New York boundary checks. An engineer can now review and apply it to this case’s sandbox.",
        )
    else:
        case.status = "Tests failed"
        reply(
            db,
            case,
            "The Pune-only correction fails for New York. I have kept the failed test output. Retry using each branch’s own time zone, or escalate this evidence to engineering.",
        )


def handle_message(db, case, message, actor, failure_demo=False):
    ctx = copy.deepcopy(case.context or {})
    recent = (
        db.query(Event)
        .filter_by(case_id=case.id)
        .order_by(Event.id.desc())
        .limit(12)
        .all()
    )
    library = article_library(db)
    knowledge = [entry for entry in library if entry["status"] == "Current"]
    record(db, case, "Message", actor, message)
    if re.search(
        r"^(status|any update|what.?s the status|what happened|progress)\b",
        message.strip(),
        re.I,
    ):
        reply(
            db,
            case,
            f"Current status: {case.status}. Classification: {case.category}. "
            + next(
                (
                    e.body
                    for e in recent
                    if e.kind in ("Response", "Verification", "Action")
                ),
                "Awaiting investigation.",
            ),
        )
        return
    words = set(re.findall(r"[a-z]{4,}", (case.title + " " + message).lower()))
    relevant = sorted(
        knowledge,
        key=lambda a: len(
            words
            & set(re.findall(r"[a-z]{4,}", (a["title"] + " " + a["body"]).lower()))
        ),
        reverse=True,
    )
    knowledge = [
        a
        for a in relevant
        if words & set(re.findall(r"[a-z]{4,}", (a["title"] + " " + a["body"]).lower()))
    ][:4]
    if knowledge:
        record(
            db,
            case,
            "Knowledge",
            "Knowledge library",
            "Retrieved related decisions and rules.",
            sources=[{"title": a["title"], "body": a["body"]} for a in knowledge],
        )
    facts, metrics = interpret(
        message,
        ctx,
        [e.body[:600] for e in reversed(recent)],
        [a["body"][:300] for a in knowledge],
    )
    record(
        db,
        case,
        "Interpretation",
        "Mira",
        "Interpreted the request and available context.",
        **metrics,
    )
    if case.status == "Closed":
        case.status = "Reopened"
        record(db, case, "Decision", actor, "Reopened for new evidence.")
    route = ctx.get("route")
    if route in (None, "unknown") or (
        case.status in ("Escalated", "Needs evidence", "Reopened")
        and facts.route != "unknown"
    ):
        route = facts.route
    ctx["route"] = route
    if failure_demo:
        ctx["failure_demo"] = True
    for key in ("branch", "day", "campaign", "problem", "users", "goal"):
        value = getattr(facts, key)
        if value:
            ctx[key] = value
    policy = next((entry for entry in library if entry["id"] == route), None)
    if route in ("calling", "collections") and policy and policy["status"] != "Current":
        case.status = "Needs evidence"
        record(
            db,
            case,
            "Blocker",
            "Knowledge library",
            "The applicable business rule needs review.",
            source=policy["title"],
            reason=policy["reason"],
        )
        reply(
            db,
            case,
            "A product owner needs to verify the applicable rule before this investigation can proceed.",
        )
    elif route == "product" and ctx.get("requirements"):
        proposal = {"statement": facts.change or message, "author": actor}
        if ctx.get("pending_change"):
            ctx.setdefault("queued_changes", []).append(proposal)
        else:
            ctx["resume_after_conflict"] = case.status
            ctx["pending_change"] = proposal["statement"]
            ctx["change_author"] = actor
        case.status = "Conflict review"
        record(
            db,
            case,
            "Conflict",
            actor,
            "New feedback requires a decision against the previous scope.",
            existing=ctx["requirements"][-1]["scope"],
            requested=proposal["statement"],
        )
        reply(
            db,
            case,
            "The earlier requirement is preserved. A product owner can adopt the proposed change or keep the previous scope.",
        )
    elif route == "collections":
        investigate_collections(db, case, ctx)
    elif route == "delivery":
        investigate_delivery(db, case, ctx, message)
    elif route == "calling":
        classify(
            db,
            case,
            "Suspected bug",
            "Requester reports a blocked calling action. Verify the applicable rule.",
        )
        if not ctx.get("campaign"):
            reply(
                db,
                case,
                "Which sandbox campaign was affected, Standard or Extended? They have different approved calling hours.",
            )
        else:
            calling = inspect_call(ctx["campaign"], ctx.get("approved_cutoff"))
            ctx["calling_report"] = calling
            standard = calling["policy_cutoff"] == calling["configured_cutoff"]
            record(
                db,
                case,
                "Evidence",
                "Dialer and policy library",
                db.get(Article, "calling").body,
                **calling,
            )
            classify(
                db,
                case,
                "Policy restriction" if standard else "Configuration",
                "The 19:00 cutoff matches approved Standard hours."
                if standard
                else "Extended permits calls until 20:00, but the setting stops them at 19:00.",
            )
            case.status = (
                "Awaiting confirmation" if standard else "Configuration review"
            )
            reply(
                db,
                case,
                "The Standard restriction is intentional. Confirm this explains the report."
                if standard
                else "The campaign owner needs to review the 19:00 setting against the approved 20:00 cutoff. The discrepancy is attached.",
            )
    elif route == "product":
        classify(
            db,
            case,
            "Enhancement"
            if facts.enhancement or case.category == "Enhancement"
            else "New feature",
            "The requester describes a desired product outcome.",
        )
        product_draft(db, case, ctx)
    else:
        case.status = "Needs evidence"
        reply(
            db,
            case,
            facts.question
            or "What should happen, what happens instead, and which screen or work process is involved?",
        )
    case.context = ctx


def act(db, case, action, actor, note):
    ctx = copy.deepcopy(case.context)
    status = case.status
    if (
        action == "retry"
        and status in ("Tests failed", "Escalated")
        and ctx.get("report")
    ):
        propose(db, case, ctx, "branch_zone")
    elif action == "align_cutoff" and status == "Configuration review":
        approved = ctx["calling_report"]["policy_cutoff"]
        result = inspect_call(ctx["campaign"], approved)
        ctx["approved_cutoff"] = approved
        ctx["calling_report"] = result
        passed = (
            result["log"][0]["result"] == "Allowed"
            and result["log"][1]["result"] == "Blocked"
        )
        case.status = "Awaiting confirmation" if passed else "Escalated"
        record(
            db,
            case,
            "Verification",
            actor,
            "Replayed the call attempt and the policy boundary in the case sandbox.",
            **result,
        )
    elif action == "apply" and status == "Awaiting review":
        review = ctx["review"]
        directory = validate_review(case.id, review)
        git(directory, "checkout", "main")
        git(directory, "merge", "--ff-only", review["commit"])
        report = collection_report(
            db, ctx["branch"], ctx["day"], review_directory=directory
        )
        ctx["verified_report"] = report
        okay = report["finance"] == report["dashboard"]
        case.status = "Awaiting confirmation" if okay else "Reopened"
        record(
            db,
            case,
            "Verification",
            actor,
            "Re-ran the original comparison against the reviewed sandbox code.",
            **report,
        )
    elif action in ("adopt", "keep", "merge") and status == "Conflict review":
        requested = ctx.pop("pending_change")
        if action == "merge" and not note.strip():
            raise ValueError(
                "Write the agreed combined requirement in the decision note."
            )
        if action in ("adopt", "merge"):
            ctx["change"] = note.strip() if action == "merge" else requested
            product_draft(db, case, ctx)
        else:
            case.status = ctx.get("resume_after_conflict") or (
                "In delivery"
                if ctx["requirements"][-1]["approval"] == "Approved"
                else "Awaiting approval"
            )
        record(
            db,
            case,
            "Decision",
            actor,
            "Adopted feedback in a new revision."
            if action in ("adopt", "merge")
            else "Retained the previous scope.",
            feedback=requested,
            stakeholder=ctx.pop("change_author", "Requester"),
            resolution=action,
            note=note,
        )
        ctx.pop("resume_after_conflict", None)
        if ctx.get("queued_changes"):
            queued = ctx["queued_changes"].pop(0)
            ctx.update(
                resume_after_conflict=case.status,
                pending_change=queued["statement"],
                change_author=queued["author"],
            )
            case.status = "Conflict review"
    elif action == "approve" and status == "Awaiting approval":
        draft = ctx["requirements"][-1]
        draft["approval"] = "Approved"
        if ctx.get("tickets"):
            ctx.setdefault("previous_tickets", []).extend(ctx["tickets"])
        ctx["tickets"] = [
            {"title": title, "state": "Open", "revision": draft["revision"]}
            for title in [
                "Confirm dependencies: " + draft["dependencies"],
                "Implement: " + draft["scope"],
                "Validate: " + draft["acceptance"],
            ]
        ]
        case.status = "In delivery"
        record(
            db,
            case,
            "Tickets",
            actor,
            "Approved requirements and created three engineering tickets.",
            tickets=ctx["tickets"],
        )
    elif action == "finish_ticket" and status == "In delivery":
        ticket = next(ticket for ticket in ctx["tickets"] if ticket["state"] == "Open")
        ticket["state"] = "Done"
        record(db, case, "Ticket", actor, ticket["title"], state="Done", evidence=note)
        if all(t["state"] == "Done" for t in ctx["tickets"]):
            case.status = "Awaiting confirmation"
    elif action == "close" and status == "Awaiting confirmation":
        if not note.strip():
            raise ValueError("Describe how you verified the original outcome.")
        case.status = "Closed"
        db.merge(
            Article(
                id="case-" + case.id,
                title=case.title,
                body=f"{case.category}: {case.title}. Verified outcome: {note}",
            )
        )
    elif action == "reopen" and status in ("Awaiting confirmation", "Closed"):
        case.status = "Reopened"
    elif action == "escalate" and status not in ("Closed", "Linked"):
        case.status = "Escalated"
        record(
            db,
            case,
            "Handoff",
            actor,
            "Engineering handoff: inspect evidence, attempts and open questions.",
            context=ctx,
            reason=note,
        )
    else:
        raise ValueError("This action is unavailable in the current case state.")
    record(db, case, "Action", actor, action.replace("_", " ").capitalize(), note=note)
    case.context = ctx
