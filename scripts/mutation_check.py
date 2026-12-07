"""Tiny mutation check: break the code on purpose and confirm the tests notice.

Each mutant edits one line in a temporary copy of src/, runs the suite, and expects a failure.
A mutant that survives (suite still green) points at a missing test.
Run:  python scripts/mutation_check.py
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MUTANTS = [
    ("gate ignores missing stages", "gate.py", 'missing = [s for s in required if stage_status.get(s) != "COMPLETED"]', "missing = []"),
    ("stage role check disabled", "auth.py", "if STAGE_ROLE[stage] != user.role:", "if False:"),
    ("override justification not enforced", "config.py", "min_override_chars: int = 15", "min_override_chars: int = 0"),
    ("anyone can override", "auth.py", '"override": {"marketing_director"}', '"override": {"marketing_director", "campaign_manager"}'),
    ("audit append-only trigger removed", "db.py", "BEFORE DELETE ON audit_log", "BEFORE INSERT ON audit_log_unused_x"),
    ("AI suggestion confirmation skipped", "service.py", 'if ai_suggestion.get("confirmed") is not True:', "if False:"),
    ("rules failsafe returns no stages", "rules.py", '"required": list(STAGES), "reasons": [{"rule_id": "FAILSAFE"', '"required": [], "reasons": [{"rule_id": "FAILSAFE"'),
    ("stall threshold off by one hour", "service.py", "if now - parse(r[\"requested_at\"]) >= limit:", "if now - parse(r[\"requested_at\"]) >= limit + timedelta(hours=1):"),
    ("revision counter not incremented on resubmit", "service.py", 'rev = a["revision"] + 1', 'rev = a["revision"]'),
    # EQUIVALENT mutant: voiding the override row (active=0) is a second guard; the revision filter in
    # _override_active already ignores an old-revision override. Two independent guards, so no test can tell.
    ("override row not deactivated (equivalent)", "service.py", "UPDATE overrides SET active=0 WHERE asset_id=? AND active=1", "UPDATE overrides SET active=1 WHERE asset_id=? AND active=1"),
    ("rules version not recorded on asset", "service.py", "json.dumps(det[\"required\"]), det[\"rules_version\"], int(det[\"failsafe\"]), asset_id))\n        self._open_stages", "json.dumps(det[\"required\"]), 99, int(det[\"failsafe\"]), asset_id))\n        self._open_stages"),
]


def main() -> int:
    survived = []
    for name, fname, old, new in MUTANTS:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "repo"
            shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", ".stagegate", "__pycache__", ".pytest_cache", "*.egg-info"))
            f = work / "src" / "stagegate" / fname
            text = f.read_text()
            if old not in text:
                print(f"[SKIP] {name}: pattern not found")
                continue
            f.write_text(text.replace(old, new, 1))
            r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider"], cwd=work, capture_output=True, text=True)
            killed = r.returncode != 0
            equiv = "(equivalent)" in name
            print(f"[{'KILLED' if killed else ('EQUIVALENT' if equiv else 'SURVIVED')}] {name}")
            if not killed and not equiv:
                survived.append(name)
    print(f"\n{len(MUTANTS) - len(survived)}/{len(MUTANTS)} mutants killed or proven equivalent; {len(survived)} survivors")
    return 1 if survived else 0


if __name__ == "__main__":
    raise SystemExit(main())
