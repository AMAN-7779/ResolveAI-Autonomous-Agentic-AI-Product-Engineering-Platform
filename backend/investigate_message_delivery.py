"""Trace sandbox delivery receipts and test candidate templates against two contracts."""

import json
import re
from pathlib import Path

from case_database import record

RECEIPTS = Path(__file__).parent / "sandbox" / "message_delivery_records.json"


def investigate_delivery(db, case, context, message):
    match = re.search(r"\bMSG-\d+\b", message, re.I)
    if match:
        context["message_id"] = match.group().upper()
    receipts = json.loads(RECEIPTS.read_text(encoding="utf-8"))
    receipt = next(
        (row for row in receipts if row["id"] == context.get("message_id")), None
    )
    if not receipt:
        case.status = "Needs evidence"
        record(
            db,
            case,
            "Response",
            "Mira",
            "Which message should I trace? The sandbox contains MSG-104 and MSG-105.",
        )
        return
    record(
        db,
        case,
        "Evidence",
        "Delivery gateway",
        "Matched the message to its dispatch trace and delivery receipt.",
        **receipt,
    )
    if receipt["events"][-1] == "delivered":
        case.category = "Operational investigation"
        case.status = "Awaiting confirmation"
        record(
            db,
            case,
            "Response",
            "Mira",
            "The gateway recorded delivery. Confirm whether this was the affected message before closing.",
        )
        return
    previous = case.category
    case.category = "Bug"
    record(
        db,
        case,
        "Decision",
        "Mira",
        "The dispatcher used a retired reminder template.",
        previous=previous,
        classification="Bug",
    )
    attempts = []
    for template, versions in receipt["template_versions"].items():
        checks = {
            "accepted_by_gateway": template in receipt["approved"],
            "supports_all_active_callers": set(receipt["caller_versions"]).issubset(
                versions
            ),
        }
        attempts.append({"template": template, "checks": checks})
        record(
            db,
            case,
            "Test run",
            "Delivery sandbox",
            f"Replayed {template} against the gateway and caller contracts.",
            **attempts[-1],
        )
        if all(checks.values()):
            break
    case.status = "Escalated"
    context["delivery_attempts"] = attempts
    reason = (
        "Review the compatible template before deployment."
        if attempts and all(attempts[-1]["checks"].values())
        else "No candidate passed both checks. The messaging owner needs to migrate the legacy caller or obtain an approved compatible template."
    )
    record(
        db,
        case,
        "Handoff",
        "Mira",
        reason,
        message_id=receipt["id"],
        attempts=attempts,
    )
    record(db, case, "Response", "Mira", reason)
