"""Audit Log Store: append-only, hash-chained event history (FR-07, NFR-02, NFR-10)."""
import hashlib
import json

GENESIS = "0" * 64


def _digest(prev, asset_id, event_type, actor_id, ts, before, after, detail) -> str:
    body = json.dumps([prev, asset_id, event_type, actor_id, ts, before, after, detail], sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()


class AuditLog:
    def __init__(self, conn, clock):
        self.conn, self.clock = conn, clock

    def append(self, event_type, actor_id, asset_id=None, before=None, after=None, detail=None) -> int:
        """Insert one event. Caller owns the transaction so the event commits with the change."""
        from .clock import iso
        row = self.conn.execute("SELECT hash FROM audit_log ORDER BY event_id DESC LIMIT 1").fetchone()
        prev = row["hash"] if row else GENESIS
        ts = iso(self.clock.now())
        b = json.dumps(before, sort_keys=True) if before is not None else None
        a = json.dumps(after, sort_keys=True) if after is not None else None
        h = _digest(prev, asset_id, event_type, actor_id, ts, b, a, detail)
        cur = self.conn.execute(
            "INSERT INTO audit_log(asset_id,event_type,actor_id,ts,before_json,after_json,detail,prev_hash,hash)"
            " VALUES(?,?,?,?,?,?,?,?,?)", (asset_id, event_type, actor_id, ts, b, a, detail, prev, h))
        return cur.lastrowid

    def for_asset(self, asset_id: int) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM audit_log WHERE asset_id=? ORDER BY event_id", (asset_id,))
        return [self._row(r) for r in rows]

    def all(self) -> list[dict]:
        return [self._row(r) for r in self.conn.execute("SELECT * FROM audit_log ORDER BY event_id")]

    @staticmethod
    def _row(r) -> dict:
        return {"event_id": r["event_id"], "asset_id": r["asset_id"], "event_type": r["event_type"],
                "actor_id": r["actor_id"], "timestamp": r["ts"],
                "before_state": json.loads(r["before_json"]) if r["before_json"] else None,
                "after_state": json.loads(r["after_json"]) if r["after_json"] else None,
                "detail": r["detail"]}

    def verify_chain(self) -> dict:
        """Recompute every hash. Any edited, removed or reordered row breaks the chain."""
        prev = GENESIS
        n = 0
        for r in self.conn.execute("SELECT * FROM audit_log ORDER BY event_id"):
            expect = _digest(prev, r["asset_id"], r["event_type"], r["actor_id"], r["ts"],
                             r["before_json"], r["after_json"], r["detail"])
            if r["prev_hash"] != prev or r["hash"] != expect:
                return {"ok": False, "broken_at_event": r["event_id"], "events_checked": n}
            prev = r["hash"]
            n += 1
        return {"ok": True, "events_checked": n}
