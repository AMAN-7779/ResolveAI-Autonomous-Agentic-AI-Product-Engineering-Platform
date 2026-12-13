"""Run repeatable HTTP evaluations in an isolated database schema and save measured outcomes."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "docs" / "EvaluationResults.json"


def main():
    env = os.environ.copy()
    # Enable provider evaluation explicitly so normal regression runs are reproducible and free.
    if "--with-model" not in sys.argv:
        env["GEMINI_API_KEY"] = ""
    db_url = os.getenv("DATABASE_URL")
    schema = "evaluation_" + uuid.uuid4().hex
    results = []
    engine = None
    with tempfile.TemporaryDirectory() as temp:
        env.update(RELAY_RUNTIME=temp, RELAY_DEMO_MODE="1")
        if db_url:
            engine = create_engine(db_url)
            with engine.begin() as connection:
                connection.execute(text(f"CREATE SCHEMA {schema}"))
            env["DATABASE_URL"] = (
                make_url(db_url)
                .update_query_dict({"options": f"-csearch_path={schema}"})
                .render_as_string(hide_password=False)
            )
        else:
            env["DATABASE_URL"] = "sqlite:///" + str(Path(temp) / "evaluation.sqlite")
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        base = f"http://127.0.0.1:{port}/api/"
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "workspace_api:app", "--port", str(port)],
            cwd=ROOT / "backend",
            env=env,
            stdout=subprocess.DEVNULL,
        )

        def api(path, body=None, role="requester"):
            request = Request(
                base + path,
                data=json.dumps(body).encode() if body is not None else None,
                headers={
                    "Authorization": "Bearer demo-" + role,
                    "Content-Type": "application/json",
                },
            )
            with urlopen(request, timeout=60) as response:
                return json.load(response)

        def check(name, value):
            results.append({"check": name, "passed": bool(value)})
            if not value:
                print("FAIL", name)

        def message(case, body):
            return api(
                "cases/" + case["id"] + "/messages",
                {"version": case["version"], "message": body},
            )

        def action(case, kind, role="requester", note=""):
            return api(
                "cases/" + case["id"] + "/actions",
                dict(version=case["version"], action=kind, note=note),
                role,
            )

        def denied(fn, status):
            try:
                fn()
            except HTTPError as exc:
                return exc.code == status
            return False

        try:
            for _ in range(100):
                try:
                    api("session")
                    break
                except OSError:
                    if server.poll() is not None:
                        raise RuntimeError("Evaluation server exited")
                    time.sleep(0.2)
            bug = api(
                "cases", {"message": "Collection dashboard shows incorrect numbers"}
            )
            check(
                "Ambiguous bug requests missing scope",
                bug["status"] == "Gathering context",
            )
            bug = message(bug, "Pune, 2026-12-10")
            check(
                "Finds the missing settled payment",
                bug["context"]["report"]["finance"]
                - bug["context"]["report"]["dashboard"]
                == 5000,
            )
            check(
                "Runs real regression tests and opens a local review",
                bug["status"] == "Awaiting review"
                and bug["context"]["review"]["passed"],
            )
            duplicate = api(
                "cases", {"message": "Pune collections differ on 2026-12-10"}
            )
            check(
                "Links a duplicate to the existing investigation",
                duplicate["context"].get("linked_case") == bug["id"],
            )
            check(
                "Rejects requester approval of code",
                denied(lambda: action(bug, "apply"), 403),
            )
            reviewed = action(bug, "apply", "engineer")
            check(
                "Corrected code reconciles the original report",
                reviewed["context"]["verified_report"]["dashboard"] == 100000,
            )
            check(
                "Rejects stale review requests",
                denied(lambda: action(bug, "apply", "engineer"), 409),
            )
            closed = action(
                reviewed,
                "close",
                note="Verified Pune dashboard and finance now both show 100000.",
            )
            check(
                "Stores verified outcomes for future retrieval",
                closed["status"] == "Closed"
                and any(a["id"] == "case-" + bug["id"] for a in api("knowledge")),
            )
            failed = api(
                "cases",
                {
                    "message": "Pune dashboard discrepancy for 2026-12-10",
                    "failure_demo": True,
                },
            )
            check(
                "Rejects a candidate failing another branch",
                failed["status"] == "Tests failed"
                and "FAIL" in failed["context"]["review"]["output"],
            )
            failed = action(failed, "retry")
            check(
                "Revises the hypothesis and tests a second candidate",
                failed["status"] == "Awaiting review"
                and failed["context"]["attempt"] == 2,
            )
            failed = action(failed, "escalate", note="Engineering review requested.")
            check(
                "Escalation retains evidence and attempts",
                failed["status"] == "Escalated"
                and any(e["kind"] == "Handoff" for e in failed["events"]),
            )
            policy = api(
                "cases", {"message": "Agents cannot call customers after 7 PM"}
            )
            check("Asks which campaign applies", policy["category"] == "Suspected bug")
            policy = message(policy, "Standard")
            check(
                "Reclassifies a suspected bug using policy",
                policy["category"] == "Policy restriction",
            )
            setting = api(
                "cases",
                {"message": "Extended campaign cannot call customers after 7 PM"},
            )
            check(
                "Distinguishes a configuration mismatch",
                setting["category"] == "Configuration",
            )
            check(
                "Restricts sandbox settings changes to engineering",
                denied(lambda: action(setting, "align_cutoff"), 403),
            )
            setting = action(setting, "align_cutoff", "engineer")
            check(
                "Replays the permitted call and the cutoff boundary",
                [line["result"] for line in setting["context"]["calling_report"]["log"]]
                == ["Allowed", "Blocked"],
            )
            check(
                "Notifies duplicate requesters after parent closure",
                api("cases/" + duplicate["id"])["status"] == "Awaiting confirmation",
            )
            product = api(
                "cases", {"message": "We need AI to improve agent productivity"}
            )
            check(
                "Does not invent a baseline or target",
                not product["context"].get("requirements"),
            )
            product = message(
                product,
                "Problem: Writing notes takes three minutes; users: Collection agents; goal: Reduce median note time from three to two minutes",
            )
            check(
                "Builds an actionable product draft",
                product["status"] == "Awaiting approval"
                and "acceptance" in product["context"]["requirements"][-1],
            )
            product = message(product, "What’s the status?")
            check(
                "A status question preserves the pending scope",
                product["status"] == "Awaiting approval"
                and len(product["context"]["requirements"]) == 1,
            )
            product = action(product, "approve", "product-owner")
            check(
                "Creates engineering tickets after approval",
                len(product["context"]["tickets"]) == 3,
            )
            product = message(
                product, "Save the notes automatically without agent approval"
            )
            check(
                "Makes a stakeholder conflict visible",
                product["status"] == "Conflict review",
            )
            product = message(product, "Add supervisor review for disputed notes.")
            check(
                "Retains the first conflict when a second arrives",
                "automatically" in product["context"]["pending_change"]
                and len(product["context"]["queued_changes"]) == 1,
            )
            product = action(
                product,
                "merge",
                "product-owner",
                "Save a draft automatically; the agent approves the final note.",
            )
            check(
                "Merged revision keeps the next conflict open",
                product["status"] == "Conflict review"
                and product["context"]["requirements"][-1]["scope"].startswith(
                    "Save a draft"
                ),
            )
            product = action(product, "keep", "product-owner")
            drafts = product["context"]["requirements"]
            check(
                "Retains approved history and creates a new review",
                len(drafts) == 2
                and drafts[0]["approval"] == "Approved"
                and drafts[1]["approval"] == "Pending",
            )
            product = action(product, "approve", "product-owner")
            for _ in range(3):
                product = action(
                    product,
                    "finish_ticket",
                    "engineer",
                    "Verified deliverable in sample environment.",
                )
            check(
                "Waits for requester outcome verification",
                product["status"] == "Awaiting confirmation",
            )
            product = action(product, "reopen", note="Pilot missed the time target")
            check("Reopens an unsuccessful delivery", product["status"] == "Reopened")
            delivery = api(
                "cases", {"message": "Customers are missing WhatsApp payment messages."}
            )
            check(
                "Requests the missing delivery reference",
                delivery["status"] == "Needs evidence",
            )
            delivery = message(delivery, "MSG-104")
            check(
                "Escalates incompatible gateway and caller contracts",
                delivery["status"] == "Escalated"
                and len(delivery["context"]["delivery_attempts"]) == 2,
            )
            received = api("cases", {"message": "Missing WhatsApp message MSG-105"})
            check(
                "Uses a successful receipt to ask for confirmation",
                received["status"] == "Awaiting confirmation",
            )
            review = {
                "status": "Disputed",
                "reason": "Policy owner is reviewing the cutoff",
                "review_id": 0,
            }
            check(
                "Restricts knowledge review to product owners",
                denied(lambda: api("knowledge/calling/reviews", review), 403),
            )
            api("knowledge/calling/reviews", review, "product-owner")
            check(
                "Prevents stale source reviews",
                denied(
                    lambda: api("knowledge/calling/reviews", review, "product-owner"),
                    409,
                ),
            )
            blocked = api(
                "cases", {"message": "Standard campaign cannot call after 7 PM"}
            )
            check(
                "Stops decisions based on a disputed policy",
                blocked["status"] == "Needs evidence"
                and any(e["kind"] == "Blocker" for e in blocked["events"]),
            )
            unknown = api(
                "cases", {"message": "Something odd happened in our warehouse."}
            )
            check(
                "Requests evidence for an unseen ambiguous report",
                unknown["status"] == "Needs evidence",
            )
            check(
                "Rejects an invalid role token",
                denied(lambda: api("cases", role="invalid"), 401),
            )
        finally:
            server.terminate()
            server.wait(timeout=20)
            if engine:
                with engine.begin() as connection:
                    connection.execute(text(f"DROP SCHEMA {schema} CASCADE"))
                engine.dispose()
            report = {
                "storage": "PostgreSQL"
                if db_url
                else "SQLite (isolated regression run)",
                "interpreter": "model enabled"
                if env.get("GEMINI_API_KEY")
                else "offline",
                "passed": sum(item["passed"] for item in results),
                "total": len(results),
                "checks": results,
            }
            RESULTS.parent.mkdir(exist_ok=True)
            RESULTS.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            print(f"{report['passed']}/{report['total']} checks passed")
        return int(any(not result["passed"] for result in results))


if __name__ == "__main__":
    raise SystemExit(main())
