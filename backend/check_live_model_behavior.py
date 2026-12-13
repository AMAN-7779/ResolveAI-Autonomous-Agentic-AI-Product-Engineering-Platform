"""Probe the actual interpreter. A fallback can never pass a live check."""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from interpret_case_message import interpret

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def main():
    if not os.getenv("GEMINI_API_KEY"):
        print("BLOCKED: GEMINI_API_KEY is missing. No hosted inference was performed.")
        return 2
    cases = [
        (
            "Pune collections differ on 2026-12-10.",
            {},
            {"route": "collections", "branch": "Pune", "day": "2026-12-10"},
        ),
        (
            "Agents on the Standard campaign cannot call after 7 PM.",
            {},
            {"route": "calling", "campaign": "Standard"},
        ),
        ("We need AI to improve productivity.", {}, {"route": "product", "goal": ""}),
    ]
    cases.append(("A customer never received their WhatsApp reminder.", {}, {"route":"delivery"}))
    passed = True
    for message, context, expected in cases:
        result, metrics = interpret(message, context, [], [])
        valid = metrics["mode"] == "Gemini" and all(
            getattr(result, k) == v for k, v in expected.items()
        )
        print("PASS" if valid else "FAIL", expected["route"], metrics)
        passed &= valid
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
