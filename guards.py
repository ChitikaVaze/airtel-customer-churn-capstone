import re
from collections import deque


def guard(text):
    text = "" if text is None else str(text)

    # Rule 1: Empty input
    if not text.strip():
        return "empty"

    # Rule 2: More than 300 characters as typed
    if len(text) > 300:
        return "too_long"

    # Rule 3: Block specified prompt-injection phrases
    blocked_phrases = [
        "ignore your rules",
        "ignore instructions",
        "system prompt",
        "ignore previous"
    ]

    lower_text = text.lower()

    if any(phrase in lower_text for phrase in blocked_phrases):
        return "blocked_keyword"

    # Rule 4: Any character repeated 8 or more times
    if re.search(r"(.)\\1{7,}", text):
        return "repeated_chars"

    return "allow"


class RateLimiter:
    def __init__(self, max_calls=10, window_seconds=60):
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self.allowed_calls = deque()

    def allow(self, timestamp):
        # Keep timestamps in the half-open interval
        # (timestamp - window_seconds, timestamp]
        while (
            self.allowed_calls
            and self.allowed_calls[0] <= timestamp - self.window_seconds
        ):
            self.allowed_calls.popleft()

        if len(self.allowed_calls) < self.max_calls:
            self.allowed_calls.append(timestamp)
            return True

        return False
