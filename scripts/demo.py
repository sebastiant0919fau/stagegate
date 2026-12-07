"""Scripted end-to-end demonstration against a running server (normal and exception paths).

    python -m stagegate serve          # terminal 1
    python scripts/demo.py             # terminal 2   (writes docs/evidence/demo_transcript.txt)
"""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
OUT = []


def call(method, path, user=None, body=None, tokens={}):
    if not tokens:
        tokens.update(json.loads(urllib.request.urlopen(BASE + "/api/demo/users").read()))
    h = {"Content-Type": "application/json"}
    if user:
        h["Authorization"] = "Bearer " + tokens[f"{user}1"]
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(body).encode() if body is not None else None, headers=h)
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def step(label, method, path, user=None, body=None, show=lambda j: ""):
    code, j = call(method, path, user, body)
    line = f"{method:5} {path:38} as {(user or 'anonymous'):18} -> {code}  {show(j)}"
    OUT.append(f"{label}\n  {line}")
    print(OUT[-1])
    return j


def section(t):
    OUT.append(f"\n=== {t} ===")
    print(OUT[-1])


section("A. NORMAL PATH: pricing email in the home market needs Legal + Brand")
a = step("1 register", "POST", "/api/assets", "campaign_manager", {"title": "Spring Sale Email", "type": "email", "regions": ["US"], "flags": {"contains_pricing": True}},
         lambda j: f"asset #{j['asset_id']} required={j['required_stages']} rules_v{j['rules_version_used']}")
i = a["asset_id"]
for st, role in (("LEGAL", "legal_reviewer"), ("BRAND", "brand_reviewer")):
    step(f"2 {st} start", "PATCH", f"/api/assets/{i}/stages/{st}", role, {"status": "IN_PROGRESS"}, lambda j: f"overall={j['overall_status']}")
    step(f"3 {st} complete", "PATCH", f"/api/assets/{i}/stages/{st}", role, {"status": "COMPLETED"}, lambda j: f"overall={j['overall_status']}")
step("4 launch check", "POST", f"/api/assets/{i}/launch-check", "campaign_manager", None, lambda j: f"ready={j['ready']} basis={j['basis']}")

section("B. EXCEPTION PATH: block, wrong role, override rules")
b = step("5 register localized ad (no claims, regional only)", "POST", "/api/assets", "campaign_manager", {"title": "Mexico Launch Display Ad", "type": "display_ad", "regions": ["MX"], "flags": {}},
         lambda j: f"asset #{j['asset_id']} required={j['required_stages']}")
j2 = b["asset_id"]
step("6 wrong role tries to start REGIONAL (expect 403)", "PATCH", f"/api/assets/{j2}/stages/REGIONAL", "brand_reviewer", {"status": "IN_PROGRESS"}, lambda j: j.get("message", ""))
step("7 brand completes", "PATCH", f"/api/assets/{j2}/stages/BRAND", "brand_reviewer", {"status": "IN_PROGRESS"})
step("7b", "PATCH", f"/api/assets/{j2}/stages/BRAND", "brand_reviewer", {"status": "COMPLETED"}, lambda j: f"overall={j['overall_status']}")
step("8 launch check with REGIONAL open (expect blocked)", "POST", f"/api/assets/{j2}/launch-check", "campaign_manager", None, lambda j: f"ready={j['ready']} missing={j['missing']}")
step("9 override without justification (expect 400)", "POST", f"/api/assets/{j2}/override", "marketing_director", {"justification": ""}, lambda j: j.get("message", ""))
step("10 non-director override (expect 403)", "POST", f"/api/assets/{j2}/override", "marketing_ops", {"justification": "Please let this launch today"}, lambda j: j.get("message", ""))
step("11 director override with reason", "POST", f"/api/assets/{j2}/override", "marketing_director", {"justification": "MX lead approved by phone; written sign-off follows Monday"},
     lambda j: f"ready={j['ready']} basis={j['basis']}")

section("C. AI ASSIST: suggestion only, human confirms")
s = step("12 ask for suggestion", "POST", "/api/assets/suggest-flags", "campaign_manager", {"text": "Clinically proven supplement. Save 25% off, results guaranteed."},
         lambda j: "suggested=" + str([k for k, v in j["flags"].items() if v["suggested"]]))
flags = {k: v["suggested"] for k, v in s["flags"].items()}
step("13 register WITHOUT confirming (expect 400)", "POST", "/api/assets", "campaign_manager", {"title": "Wellness Post", "type": "paid_social", "regions": ["US"], "flags": flags, "ai_suggestion": {"flags": flags}}, lambda j: j.get("message", ""))
c = step("14 register WITH confirmation", "POST", "/api/assets", "campaign_manager", {"title": "Wellness Post", "type": "paid_social", "regions": ["US"], "flags": flags, "ai_suggestion": {"confirmed": True, "flags": flags}},
         lambda j: f"asset #{j['asset_id']} source={j['flags_source']} required={j['required_stages']}")
k = c["asset_id"]

section("D. REJECTION, RESUBMISSION, ESCALATION")
step("15 legal start", "PATCH", f"/api/assets/{k}/stages/LEGAL", "legal_reviewer", {"status": "IN_PROGRESS"})
step("16 legal rejects with reason", "PATCH", f"/api/assets/{k}/stages/LEGAL", "legal_reviewer", {"status": "REJECTED", "comment": "Remove 'clinically proven' claim; add disclaimer"}, lambda j: f"overall={j['overall_status']}")
step("17 resubmit revised asset", "POST", f"/api/assets/{k}/resubmit", "campaign_manager", {"title": "Wellness Post v2"}, lambda j: f"revision={j['revision']} stages={[s['status'] for s in j['stages']]}")
step("18 advance demo clock 49h", "POST", "/api/demo/advance-clock", None, {"hours": 49}, lambda j: j["now"])
step("19 escalation sweep", "POST", "/api/admin/sweep", "marketing_ops", {}, lambda j: f"{len(j)} stalled stage alert(s)")

section("E. AUDIT")
log = step("20 audit log for asset 2 (ops)", "GET", f"/api/assets/{j2}/audit-log", "marketing_ops", None, lambda j: f"{len(j)} events")
step("21 audit log as campaign manager (expect 403)", "GET", f"/api/assets/{j2}/audit-log", "campaign_manager", None, lambda j: j.get("message", ""))
step("22 verify audit hash chain", "GET", "/api/audit/verify", "marketing_ops", None, lambda j: str(j))
OUT.append("\nAudit export, asset #%d:" % j2)
for e in log:
    OUT.append(f"  #{e['event_id']:<3} {e['timestamp'][:19]}  {e['event_type']:<22} {e['actor_id']:<20} {e['detail'] or ''}")
p = Path(__file__).resolve().parents[1] / "docs/evidence/demo_transcript.txt"
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text("\n".join(OUT) + "\n")
print(f"\nwrote {p}")
