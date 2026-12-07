"""Application service: orchestrates the components for each use case.

Every public method follows the same order: authenticate (done by caller) -> authorize ->
validate -> change state -> append audit event -> commit. A denied attempt is itself audited.
"""
import json
from datetime import timedelta

from . import gate, rules
from .ai_assist import Classifier, KeywordClassifier, suggest_flags
from .audit import AuditLog
from .auth import STAGE_ROLE, STAGES, AccessControl, User
from .clock import Clock, iso, parse
from .config import Config
from .db import connect, init
from .errors import Conflict, Forbidden, NotFound, ValidationError
from .integration import FileTracker, Tracker, sync_pending
from .rules import FLAGS, RulesTable, validate_asset_input

# Stage state machine (FR-03): NOT_STARTED -> IN_PROGRESS -> COMPLETED | REJECTED
TRANSITIONS = {"NOT_STARTED": {"IN_PROGRESS"}, "IN_PROGRESS": {"COMPLETED", "REJECTED"},
               "COMPLETED": set(), "REJECTED": set()}


class StageGate:
    def __init__(self, config: Config | None = None, clock: Clock | None = None,
                 classifier: Classifier | None = None, tracker: Tracker | None = None):
        self.cfg = config or Config()
        self.cfg.ensure_dirs()
        self.clock = clock or Clock()
        self.conn = connect(self.cfg.db_path)
        init(self.conn)
        self.audit = AuditLog(self.conn, self.clock)
        self.access = AccessControl(self.conn)
        self.rules = RulesTable(self.conn, self.clock)
        self.classifier = classifier or KeywordClassifier()
        self.tracker = tracker or FileTracker(f"{self.cfg.state_dir}/tracker_mirror.jsonl")

    # ---------- helpers ----------
    def _now(self) -> str:
        return iso(self.clock.now())

    def _deny(self, user: User, action: str, asset_id, exc: Forbidden):
        """Audit the refused attempt (FR-08, NFR-02), then re-raise."""
        self.audit.append("access_denied", user.user_id, asset_id, detail=f"{action}: {exc}")
        self.conn.commit()
        raise exc

    def _authorize(self, user: User, action: str, asset_id=None):
        try:
            self.access.authorize(user, action)
        except Forbidden as exc:
            self._deny(user, action, asset_id, exc)

    def _stage_map(self, asset_id: int) -> dict:
        return {r["stage"]: r for r in self.conn.execute("SELECT * FROM stage_status WHERE asset_id=?", (asset_id,))}

    def _asset_row(self, asset_id: int):
        row = self.conn.execute("SELECT * FROM assets WHERE asset_id=?", (asset_id,)).fetchone()
        if not row:
            raise NotFound(f"asset {asset_id} not found")
        return row

    def _override_active(self, asset_id: int, revision: int):
        return self.conn.execute("SELECT * FROM overrides WHERE asset_id=? AND revision=? AND active=1",
                                 (asset_id, revision)).fetchone()

    def _recompute(self, asset_id: int, actor_id: str) -> dict:
        """Re-run the gate and persist overall_status. Audit only when the status changes."""
        a = self._asset_row(asset_id)
        required = json.loads(a["required_stages_json"])
        statuses = {s: r["status"] for s, r in self._stage_map(asset_id).items()}
        verdict = gate.evaluate(required, statuses, bool(self._override_active(asset_id, a["revision"])))
        if verdict["status"] != a["overall_status"]:
            self.conn.execute("UPDATE assets SET overall_status=? WHERE asset_id=?", (verdict["status"], asset_id))
            self.audit.append("overall_status_change", actor_id, asset_id,
                              before={"overall_status": a["overall_status"]},
                              after={"overall_status": verdict["status"], "basis": verdict["basis"]})
        return verdict

    def _sync(self, asset_id: int):
        """Queue a status push and try to deliver it. Failure is recorded, never raised (stretch goal)."""
        v = self.get_asset_unchecked(asset_id)
        payload = {"asset_id": asset_id, "title": v["title"], "overall_status": v["overall_status"],
                   "stages": {s["stage"]: s["status"] for s in v["stages"]}, "pushed_at": self._now()}
        self.conn.execute("INSERT INTO tracker_outbox(asset_id,payload_json) VALUES(?,?)",
                          (asset_id, json.dumps(payload, sort_keys=True)))
        self.conn.commit()
        sync_pending(self.conn, self.tracker, self.clock)

    def _notify(self, kind, asset_id, stage, message, recipient_ids, dedupe_key=None) -> bool:
        try:
            self.conn.execute(
                "INSERT INTO notifications(asset_id,stage,kind,recipients_json,message,created_at,dedupe_key) VALUES(?,?,?,?,?,?,?)",
                (asset_id, stage, kind, json.dumps(sorted(set(recipient_ids))), message, self._now(), dedupe_key))
        except Exception:  # duplicate dedupe_key: already notified
            return False
        self.audit.append("notification", "system", asset_id, detail=f"{kind} {stage or ''} -> {sorted(set(recipient_ids))}")
        return True

    def _ops_and_owner(self, asset_row) -> list[str]:
        return self.access.users_in_role("marketing_ops") + [asset_row["created_by"]]

    # ---------- intake ----------
    def suggest(self, user: User, text: str) -> dict:
        self._authorize(user, "suggest_flags")
        if not isinstance(text, str) or not text.strip() or len(text) > 5000:
            raise ValidationError("text is required (max 5000 characters)")
        return suggest_flags(self.classifier, text)

    def _determine_and_store(self, asset_id: int, attrs: dict, revision: int, actor: str) -> dict:
        det = self.rules.determine(attrs)
        self.conn.execute(
            "INSERT INTO determinations(asset_id,revision,rules_version,required_json,reasons_json,failsafe,created_at)"
            " VALUES(?,?,?,?,?,?,?)",
            (asset_id, revision, det["rules_version"], json.dumps(det["required"]),
             json.dumps(det["reasons"]), int(det["failsafe"]), self._now()))
        self.audit.append("stages_determined", "system", asset_id,
                          after={"required": det["required"], "rules_version": det["rules_version"],
                                 "failsafe": det["failsafe"], "rules_fired": [r["rule_id"] for r in det["reasons"]]})
        return det

    def _open_stages(self, asset_id: int, required: list[str]):
        now = self._now()
        self.conn.execute("DELETE FROM stage_status WHERE asset_id=?", (asset_id,))
        for s in required:
            self.conn.execute("INSERT INTO stage_status(asset_id,stage,status,updated_at,requested_at) VALUES(?,?,?,?,?)",
                              (asset_id, s, "NOT_STARTED", now, now))

    def register_asset(self, user: User, title, type_, regions, flags, ai_suggestion=None) -> dict:
        """FR-01/FR-02. ai_suggestion, if used, must carry confirmed=true (NFR-07)."""
        self._authorize(user, "register_asset")
        attrs = validate_asset_input(title, type_, regions, flags)
        source, suggested = "manual", None
        if ai_suggestion is not None:
            if ai_suggestion.get("confirmed") is not True:
                raise ValidationError("AI-suggested flags must be explicitly confirmed by the Campaign Manager")
            suggested = {f: bool(ai_suggestion.get("flags", {}).get(f, False)) for f in FLAGS}
            source = "ai_suggestion_confirmed" if suggested == attrs["flags"] else "ai_suggestion_edited"
        cur = self.conn.execute(
            "INSERT INTO assets(title,type,regions_json,flags_json,flags_source,ai_suggested_json,required_stages_json,"
            "rules_version,failsafe,revision,overall_status,created_by,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (attrs["title"], attrs["type"], json.dumps(attrs["regions"]), json.dumps(attrs["flags"]), source,
             json.dumps(suggested) if suggested else None, "[]", None, 0, 1, gate.NOT_READY, user.user_id, self._now()))
        asset_id = cur.lastrowid
        self.audit.append("asset_registered", user.user_id, asset_id, after={**attrs, "flags_source": source})
        det = self._determine_and_store(asset_id, attrs, 1, user.user_id)
        self.conn.execute("UPDATE assets SET required_stages_json=?, rules_version=?, failsafe=? WHERE asset_id=?",
                          (json.dumps(det["required"]), det["rules_version"], int(det["failsafe"]), asset_id))
        self._open_stages(asset_id, det["required"])
        if det["failsafe"]:
            self._notify("rules_unavailable", asset_id, None,
                         "Rules Table unavailable: all three review stages were required (fail-safe).",
                         self.access.users_in_role("marketing_ops"))
        verdict = self._recompute(asset_id, user.user_id)
        self.conn.commit()
        self._sync(asset_id)
        return self.get_asset_unchecked(asset_id) | {"launch_check": verdict}

    # ---------- review ----------
    def update_stage(self, user: User, asset_id: int, stage: str, new_status: str, comment: str | None = None) -> dict:
        """FR-03/FR-08. Only the owning reviewer role may change a stage."""
        a = self._asset_row(asset_id)
        if stage not in STAGES:
            raise ValidationError(f"stage must be one of {STAGES}")
        try:
            self.access.authorize_stage(user, stage)
        except Forbidden as exc:
            self._deny(user, f"update_stage:{stage}->{new_status}", asset_id, exc)
        stages = self._stage_map(asset_id)
        if stage not in stages:
            raise ValidationError(f"stage {stage} is not required for asset {asset_id}")
        old = stages[stage]["status"]
        if new_status not in TRANSITIONS.get(old, set()):
            raise Conflict(f"illegal transition {old} -> {new_status}")
        if new_status == "REJECTED" and not (comment or "").strip():
            raise ValidationError("a rejection requires a comment so the Campaign Manager can act on it")
        self.conn.execute("UPDATE stage_status SET status=?, reviewer_id=?, comment=?, updated_at=? WHERE asset_id=? AND stage=?",
                          (new_status, user.user_id, (comment or "").strip() or None, self._now(), asset_id, stage))
        self.audit.append("stage_status_change", user.user_id, asset_id,
                          before={"stage": stage, "status": old}, after={"stage": stage, "status": new_status},
                          detail=(comment or "").strip() or None)
        self._recompute(asset_id, user.user_id)
        self.conn.commit()
        self._sync(asset_id)
        return self.get_asset_unchecked(asset_id)

    # ---------- gate ----------
    def launch_check(self, user: User, asset_id: int) -> dict:
        """FR-04. Ready/Not-Ready plus the missing stages. A block alerts the owner and Ops."""
        self._authorize(user, "launch_check", asset_id)
        a = self._asset_row(asset_id)
        verdict = self._recompute(asset_id, user.user_id)
        if not verdict["ready"]:
            self.audit.append("launch_blocked", user.user_id, asset_id, after={"missing": verdict["missing"]})
            self._notify("launch_blocked", asset_id, None,
                         f"Launch blocked for '{a['title']}': stages not completed: {', '.join(verdict['missing'])}",
                         self._ops_and_owner(a))
        else:
            self.audit.append("launch_check_passed", user.user_id, asset_id, after={"basis": verdict["basis"]})
        self.conn.commit()
        self._sync(asset_id)
        return verdict

    def override(self, user: User, asset_id: int, justification: str) -> dict:
        """FR-05. Director only, with a real written reason. Applies to the current revision only."""
        self._authorize(user, "override", asset_id)
        a = self._asset_row(asset_id)
        text = (justification or "").strip()
        if len(text) < self.cfg.min_override_chars:
            raise ValidationError(f"override needs a written justification of at least {self.cfg.min_override_chars} characters")
        verdict = self._recompute(asset_id, user.user_id)
        if verdict["basis"] == "all_required_stages_completed":
            raise Conflict("nothing to override: all required stages are completed")
        if self._override_active(asset_id, a["revision"]):
            raise Conflict("an override is already active for this revision")
        self.conn.execute("INSERT INTO overrides(asset_id,revision,approver_id,justification,overridden_at,resulting_status) VALUES(?,?,?,?,?,?)",
                          (asset_id, a["revision"], user.user_id, text, self._now(), gate.READY))
        self.audit.append("override", user.user_id, asset_id,
                          before={"overall_status": a["overall_status"], "missing": verdict["missing"]},
                          after={"overall_status": gate.READY, "basis": "director_override"}, detail=text)
        verdict = self._recompute(asset_id, user.user_id)
        self.conn.commit()
        self._sync(asset_id)
        return verdict

    def resubmit(self, user: User, asset_id: int, title=None, regions=None, flags=None) -> dict:
        """After a rejection the Campaign Manager revises and resubmits (Design Change DC-2).

        The revision counter increments, prior approvals and any override are voided (they applied
        to the old content), and the Rules Engine runs again against the CURRENT rules version.
        """
        self._authorize(user, "resubmit_asset", asset_id)
        a = self._asset_row(asset_id)
        stages = self._stage_map(asset_id)
        if not any(s["status"] == "REJECTED" for s in stages.values()):
            raise Conflict("resubmission is only allowed after a stage has been rejected")
        attrs = validate_asset_input(title or a["title"], a["type"], regions or json.loads(a["regions_json"]),
                                     flags if flags is not None else json.loads(a["flags_json"]))
        rev = a["revision"] + 1
        voided = self.conn.execute("UPDATE overrides SET active=0 WHERE asset_id=? AND active=1", (asset_id,)).rowcount
        det = self._determine_and_store(asset_id, attrs, rev, user.user_id)
        self.conn.execute("UPDATE assets SET title=?, regions_json=?, flags_json=?, flags_source='manual', required_stages_json=?,"
                          " rules_version=?, failsafe=?, revision=? WHERE asset_id=?",
                          (attrs["title"], json.dumps(attrs["regions"]), json.dumps(attrs["flags"]),
                           json.dumps(det["required"]), det["rules_version"], int(det["failsafe"]), rev, asset_id))
        self._open_stages(asset_id, det["required"])
        self.audit.append("asset_resubmitted", user.user_id, asset_id, after={"revision": rev, "overrides_voided": voided, **attrs})
        self._recompute(asset_id, user.user_id)
        self.conn.commit()
        self._sync(asset_id)
        return self.get_asset_unchecked(asset_id)

    # ---------- escalation ----------
    def run_sweep(self, user: User | None = None) -> list[dict]:
        """FR-06. Notify the owner and Ops once per stalled stage per revision. 'user' None = scheduler."""
        if user is not None:
            self._authorize(user, "run_sweep")
        limit = timedelta(hours=self.cfg.stall_threshold_hours)
        now = self.clock.now()
        sent = []
        q = ("SELECT s.*, a.title, a.revision, a.created_by FROM stage_status s JOIN assets a USING(asset_id) "
             "WHERE s.status IN ('NOT_STARTED','IN_PROGRESS')")
        for r in self.conn.execute(q).fetchall():
            if now - parse(r["requested_at"]) >= limit:
                key = f"stall:{r['asset_id']}:{r['stage']}:{r['revision']}"
                msg = f"{r['stage']} review for '{r['title']}' has been open >= {self.cfg.stall_threshold_hours:g}h"
                if self._notify("stage_stalled", r["asset_id"], r["stage"], msg,
                                self.access.users_in_role("marketing_ops") + [r["created_by"]], key):
                    sent.append({"asset_id": r["asset_id"], "stage": r["stage"]})
        self.conn.commit()
        return sent

    def my_tasks(self, user: User) -> list[dict]:
        """Task + Queue view: open review stages owned by the caller's role, oldest first."""
        rows = self.conn.execute(
            "SELECT s.asset_id, s.stage, s.status, s.requested_at, a.title FROM stage_status s JOIN assets a USING(asset_id) "
            "WHERE s.status IN ('NOT_STARTED','IN_PROGRESS') ORDER BY s.requested_at, s.asset_id").fetchall()
        return [dict(r) for r in rows if STAGE_ROLE[r["stage"]] == user.role]

    def notifications(self, user: User) -> list[dict]:
        self._authorize(user, "view_notifications")
        return [dict(r) | {"recipients": json.loads(r["recipients_json"])}
                for r in self.conn.execute("SELECT * FROM notifications ORDER BY id")]

    # ---------- reads ----------
    def get_asset_unchecked(self, asset_id: int) -> dict:
        a = self._asset_row(asset_id)
        ov = self._override_active(asset_id, a["revision"])
        det = self.conn.execute("SELECT * FROM determinations WHERE asset_id=? ORDER BY id DESC LIMIT 1", (asset_id,)).fetchone()
        stages = [{"stage": s, "status": r["status"], "reviewer_id": r["reviewer_id"], "comment": r["comment"],
                   "updated_at": r["updated_at"], "requested_at": r["requested_at"], "owner_role": STAGE_ROLE[s]}
                  for s, r in sorted(self._stage_map(asset_id).items(), key=lambda kv: STAGES.index(kv[0]))]
        return {"asset_id": a["asset_id"], "title": a["title"], "type": a["type"],
                "regions": json.loads(a["regions_json"]), "content_flags": json.loads(a["flags_json"]),
                "flags_source": a["flags_source"], "ai_suggested_flags": json.loads(a["ai_suggested_json"]) if a["ai_suggested_json"] else None,
                "required_stages": json.loads(a["required_stages_json"]), "rules_version_used": a["rules_version"],
                "failsafe": bool(a["failsafe"]), "rules_fired": json.loads(det["reasons_json"]) if det else [],
                "revision": a["revision"], "overall_status": a["overall_status"], "stages": stages,
                "override": ({"approver_id": ov["approver_id"], "justification": ov["justification"],
                              "overridden_at": ov["overridden_at"]} if ov else None),
                "created_by": a["created_by"], "created_at": a["created_at"]}

    def get_asset(self, user: User, asset_id: int) -> dict:
        return self.get_asset_unchecked(asset_id)

    def list_assets(self, user: User) -> list[dict]:
        ids = [r["asset_id"] for r in self.conn.execute("SELECT asset_id FROM assets ORDER BY asset_id DESC")]
        return [self.get_asset_unchecked(i) for i in ids]

    def audit_log(self, user: User, asset_id: int) -> list[dict]:
        """FR-07."""
        self._authorize(user, "view_audit", asset_id)
        self._asset_row(asset_id)
        return self.audit.for_asset(asset_id)

    def verify_audit(self, user: User) -> dict:
        self._authorize(user, "view_audit")
        return self.audit.verify_chain()

    def explain_determination(self, asset_id: int) -> dict:
        """NFR-03: re-run the STORED rules version on the STORED attributes and compare."""
        a = self._asset_row(asset_id)
        det = self.conn.execute("SELECT * FROM determinations WHERE asset_id=? ORDER BY id DESC LIMIT 1", (asset_id,)).fetchone()
        if det["rules_version"] is None:
            return {"reproducible": True, "failsafe": True, "required": json.loads(det["required_json"])}
        table = self.rules.get_version(det["rules_version"])
        required, _ = rules.evaluate(table, {"type": a["type"], "regions": json.loads(a["regions_json"]),
                                             "flags": json.loads(a["flags_json"])})
        return {"reproducible": required == json.loads(det["required_json"]), "rules_version": det["rules_version"],
                "recomputed": required, "stored": json.loads(det["required_json"])}

    def publish_rules(self, user: User, table: dict) -> int:
        self._authorize(user, "publish_rules")
        v = self.rules.publish(table, user.user_id)
        self.audit.append("rules_published", user.user_id, None, after={"version": v})
        self.conn.commit()
        return v

    # ---------- seeding (demo/test only) ----------
    def seed_users(self) -> dict:
        """Create one demo user per role with a random token. Tokens are returned once, never stored in plaintext."""
        from .auth import ROLES, hash_token, new_token
        tokens = {}
        for role in ROLES:
            uid = f"{role}1"
            tok = new_token()
            self.conn.execute("INSERT OR IGNORE INTO users(user_id,name,role,token_hash) VALUES(?,?,?,?)",
                              (uid, role.replace("_", " ").title() + " (demo)", role, hash_token(tok)))
            tokens[uid] = tok
        self.conn.commit()
        return tokens
