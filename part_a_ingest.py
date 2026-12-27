"""Part A, Task 2: fetch all tickets from the offline paginated API."""
import json
import os
import time

import requests

from mock_api import MockTicketAPI


def fetch_all(api, per_page=50, sleep=time.sleep):
    """Fetch every page, retry transient failures, and return rows plus run statistics."""
    token = os.environ.get("CARE_API_TOKEN", "demo-key")
    headers = {"Authorization": f"Bearer {token}"}
    rows = []
    stats = {
        "raw_rows_fetched": 0,
        "unique_tickets": 0,
        "duplicates_removed": 0,
        "api_calls": 0,
        "pages_with_data": 0,
        "rate_limited_429": 0,
        "timeouts": 0,
        "simulated_wait_seconds": 0,
        "auth_failure_status": None,
        "auth_failure_retried": False,
    }

    page = 1
    while True:
        consecutive_failures = 0
        while True:
            stats["api_calls"] += 1
            try:
                response = api.get(page=page, per_page=per_page, headers=headers)
            except requests.exceptions.Timeout:
                stats["timeouts"] += 1
                consecutive_failures += 1
                if consecutive_failures >= 5:
                    raise RuntimeError(f"Page {page} failed after 5 consecutive timeouts/rate limits")
                wait_seconds = 2 ** (consecutive_failures - 1)
                stats["simulated_wait_seconds"] += wait_seconds
                sleep(wait_seconds)
                continue

            status = response.status_code
            if status in (400, 401):
                raise RuntimeError(f"Ticket API returned HTTP {status}")
            if status == 429:
                stats["rate_limited_429"] += 1
                consecutive_failures += 1
                if consecutive_failures >= 5:
                    raise RuntimeError(f"Page {page} failed after 5 consecutive timeouts/rate limits")
                retry_after = response.headers.get("Retry-After")
                wait_seconds = int(retry_after) if retry_after is not None else 2 ** (consecutive_failures - 1)
                stats["simulated_wait_seconds"] += wait_seconds
                sleep(wait_seconds)
                continue
            if not response.ok:
                raise RuntimeError(f"Ticket API returned HTTP {status}")

            batch = response.json()
            if not isinstance(batch, list):
                raise RuntimeError(f"Ticket API page {page} did not return a JSON list")
            break

        if len(batch) == 0:
            break
        stats["pages_with_data"] += 1
        rows.extend(batch)
        page += 1

    stats["raw_rows_fetched"] = len(rows)
    seen = set()
    unique_rows = []
    for row in rows:
        ticket_id = row.get("ticket_id")
        if ticket_id not in seen:
            seen.add(ticket_id)
            unique_rows.append(row)
    stats["unique_tickets"] = len(unique_rows)
    stats["duplicates_removed"] = len(rows) - len(unique_rows)
    return unique_rows, stats


def check_auth_failure():
    """Verify that the API rejects a request without the bearer header, without retrying."""
    api = MockTicketAPI()
    status = None
    retried = False
    try:
        response = api.get(page=1, per_page=50)  # deliberately no Authorization header
        status = response.status_code
        if status in (400, 401):
            raise RuntimeError(f"Ticket API returned HTTP {status}")
    except RuntimeError as exc:
        message = str(exc)
        if "401" in message:
            status = 401
        else:
            raise
    return status, retried


def main():
    os.makedirs("outputs", exist_ok=True)
    api = MockTicketAPI()
    rows, stats = fetch_all(api, per_page=50, sleep=lambda seconds: None)
    stats["auth_failure_status"], stats["auth_failure_retried"] = check_auth_failure()

    with open("outputs/tickets_fetched.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2)
    with open("outputs/ingest_report.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)

    print("Ticket ingestion complete")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
