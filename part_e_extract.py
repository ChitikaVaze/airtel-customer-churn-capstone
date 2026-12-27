
import sys
from pathlib import Path

PROJECT_DIR = Path("/content/Airtel_Capstone")
sys.path.insert(0, str(PROJECT_DIR))

mock_files = list(PROJECT_DIR.rglob("mock_llm.py"))
if not mock_files:
    raise FileNotFoundError("mock_llm.py not found")

sys.path.insert(0, str(mock_files[0].parent))

from contract import build_prompt, parse, check
from mock_llm import mock_extract


def extract(ticket_id, text, max_attempts):
    feedback = ""
    last_failure = ""

    for attempt in range(1, max_attempts + 1):
        prompt = build_prompt(text, feedback)

        try:
            raw = mock_extract(prompt, ticket_id, attempt)
            result = parse(raw)
        except ValueError as e:
            last_failure = f"parse: {e}"
            feedback = last_failure
            continue

        problems = check(result)
        if problems:
            last_failure = "validation: " + "; ".join(problems)
            feedback = last_failure
            continue

        return {
            "ticket_id": ticket_id,
            "status": "accepted",
            "attempts": attempt,
            "failure_reason": "",
            "result": result
        }

    return {
        "ticket_id": ticket_id,
        "status": "rejected",
        "attempts": max_attempts,
        "failure_reason": last_failure,
        "result": None
    }
