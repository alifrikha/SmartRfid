"""Minimal example: push an event from an external camera / AI agent script.

Usage:
    python simulate_agent.py unclear_piece
    python simulate_agent.py missing_info
    python simulate_agent.py ready
"""

from __future__ import annotations

import json
import sys
import urllib.request

BASE_URL = "http://127.0.0.1:8000"
EVENT_TYPES = ("unclear_piece", "missing_info", "product_added", "ready")


def push_event(event_type: str, product_name: str | None = None) -> dict:
    payload = {"event_type": event_type}
    if product_name:
        payload["product_name"] = product_name
    request = urllib.request.Request(
        f"{BASE_URL}/api/agent-event",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.load(response)


if __name__ == "__main__":
    event = sys.argv[1] if len(sys.argv) > 1 else "unclear_piece"
    if event not in EVENT_TYPES:
        raise SystemExit(f"Événement inconnu. Choisissez parmi : {', '.join(EVENT_TYPES)}")
    result = push_event(event, "Pièce #42")
    print(json.dumps(result, ensure_ascii=False, indent=2))
