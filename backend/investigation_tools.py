"""Read-only evidence tools and tested code proposals in an isolated Git repository."""

import difflib
import shutil
import subprocess
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from case_database import Payment, ROOT, RUNTIME

ZONES = {"Pune": "Asia/Kolkata", "New York": "America/New_York"}
SOURCE = ROOT / "backend" / "sandbox"
MODULE = "collection_business_date.py"


def collection_report(db, branch, day, review_directory=None):
    zone = ZoneInfo(ZONES[branch])
    import importlib.util

    source = (review_directory or SOURCE) / MODULE
    spec = importlib.util.spec_from_file_location("reporting_rule", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows = []
    for payment in (
        db.query(Payment)
        .filter_by(branch=branch, status="Settled")
        .order_by(Payment.id)
    ):
        instant = datetime.fromisoformat(payment.occurred)
        local_day = instant.astimezone(zone).date().isoformat()
        dashboard_day = module.business_date(payment.occurred, ZONES[branch])
        if day in (local_day, dashboard_day):
            rows.append(
                dict(
                    id=payment.id,
                    amount=payment.amount,
                    timestamp=payment.occurred,
                    dashboard_date=dashboard_day,
                    finance_date=local_day,
                )
            )
    dashboard = sum(row["amount"] for row in rows if row["dashboard_date"] == day)
    finance = sum(row["amount"] for row in rows if row["finance_date"] == day)
    return dict(
        branch=branch, date=day, dashboard=dashboard, finance=finance, payments=rows
    )


def run(args, directory):
    return subprocess.run(
        args,
        cwd=directory,
        capture_output=True,
        text=True,
        timeout=25,
        encoding="utf-8",
        errors="replace",
    )


def git(directory, *args):
    result = run(
        [
            "git",
            "-c",
            "user.name=Relay Sandbox",
            "-c",
            "user.email=sandbox@localhost",
            *args,
        ],
        directory,
    )
    if result.returncode:
        raise RuntimeError(result.stderr[-1200:])
    return result.stdout.strip()


def prepare_review(case_id, revision, strategy):
    # Each attempt has an immutable base and its own repository. No model-written commands execute.
    directory = RUNTIME / "reviews" / case_id / str(revision)
    directory.mkdir(parents=True, exist_ok=True)
    if not (directory / ".git").exists():
        for file in SOURCE.glob("*.py"):
            shutil.copyfile(file, directory / file.name)
        git(directory, "init", "-b", "main")
        git(directory, "add", "*.py")
        git(directory, "commit", "-m", "Capture original sandbox reporting behavior")
    original = (SOURCE / MODULE).read_text()
    replacement = (
        'ZoneInfo("Asia/Kolkata")'
        if strategy == "single_zone"
        else "ZoneInfo(branch_timezone)"
    )
    changed = original.replace('ZoneInfo("UTC")', replacement)
    git(directory, "checkout", "-B", "proposed-fix", "main")
    baseline = run(
        [sys.executable, "-B", "-m", "unittest", "discover", "-v"], directory
    )
    (directory / MODULE).write_text(changed, encoding="utf-8")
    tests = run([sys.executable, "-B", "-m", "unittest", "discover", "-v"], directory)
    git(directory, "add", MODULE)
    git(
        directory,
        "commit",
        "--allow-empty",
        "-m",
        "Use local business date for settlement reporting",
    )
    return dict(
        original_source=original,
        baseline_output=baseline.stderr[-4000:],
        passed=tests.returncode == 0,
        output=(tests.stdout + tests.stderr)[-4000:],
        diff="".join(
            difflib.unified_diff(
                original.splitlines(True),
                changed.splitlines(True),
                fromfile="main/" + MODULE,
                tofile="proposed-fix/" + MODULE,
            )
        ),
        commit=git(directory, "rev-parse", "HEAD"),
        revision=revision,
        strategy=strategy,
    )


def validate_review(case_id, review):
    directory = RUNTIME / "reviews" / case_id / str(review["revision"])
    if git(directory, "rev-parse", "HEAD") != review["commit"] or git(
        directory, "diff", "HEAD", "--", MODULE
    ):
        raise RuntimeError("The reviewed source changed. Create a fresh proposal.")
    result = run([sys.executable, "-B", "-m", "unittest", "discover", "-v"], directory)
    if result.returncode:
        raise RuntimeError("Verification tests failed: " + result.stderr[-800:])
    return directory
