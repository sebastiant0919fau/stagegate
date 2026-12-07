"""Integration Adapter: pushes asset status to an external tracker (stretch goal, FR-adjacent).

The registry stays authoritative. A sync failure is recorded and retried; it can never change
readiness (see service._sync). FileTracker stands in for a real tracker API (Jira, Asana, ...).
"""
import json
from pathlib import Path
from typing import Protocol

from .clock import iso


class Tracker(Protocol):
    def push(self, payload: dict) -> None: ...


class FileTracker:
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def push(self, payload: dict) -> None:
        with self.path.open("a") as fh:
            fh.write(json.dumps(payload, sort_keys=True) + "\n")


def sync_pending(conn, tracker: Tracker, clock) -> dict:
    sent = failed = 0
    for row in conn.execute("SELECT * FROM tracker_outbox WHERE synced_at IS NULL ORDER BY id").fetchall():
        try:
            tracker.push(json.loads(row["payload_json"]))
            conn.execute("UPDATE tracker_outbox SET synced_at=?, attempts=attempts+1, last_error=NULL WHERE id=?",
                         (iso(clock.now()), row["id"]))
            sent += 1
        except Exception as exc:  # noqa: BLE001
            conn.execute("UPDATE tracker_outbox SET attempts=attempts+1, last_error=? WHERE id=?",
                         (f"{type(exc).__name__}: {exc}", row["id"]))
            failed += 1
    conn.commit()
    return {"sent": sent, "failed": failed}
