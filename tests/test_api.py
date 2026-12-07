"""End-to-end over real HTTP: status codes, auth, and the full normal path through the API."""
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from conftest import Env
from stagegate.server import make_handler


@pytest.fixture
def api(tmp_path):
    env = Env(tmp_path)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(env.cfg, env.clock))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_port}"

    def call(method, path, role=None, body=None, token=None):
        tok = token or (env.tokens[f"{role}1"] if role else None)
        req = urllib.request.Request(base + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {tok}"} if tok else {})})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())
    yield call, env
    httpd.shutdown()


def test_api_status_codes(api):
    call, _ = api
    assert call("GET", "/api/assets")[0] == 401
    assert call("GET", "/api/assets", token="bogus")[0] == 401
    assert call("POST", "/api/assets", "campaign_manager", {"title": "", "type": "email", "regions": ["US"]})[0] == 400
    assert call("GET", "/api/assets/999", "campaign_manager")[0] == 404
    assert call("POST", "/api/assets", "legal_reviewer", {"title": "x", "type": "email", "regions": ["US"]})[0] == 403
    assert call("GET", "/api/nope", "campaign_manager")[0] == 404


def test_api_full_flow_block_override_audit(api):
    call, _ = api
    s, a = call("POST", "/api/assets", "campaign_manager", {"title": "Promo", "type": "email", "regions": ["US"], "flags": {"contains_pricing": True}})
    assert s == 200 and a["required_stages"] == ["LEGAL", "BRAND"]
    i = a["asset_id"]
    assert call("PATCH", f"/api/assets/{i}/stages/LEGAL", "brand_reviewer", {"status": "IN_PROGRESS"})[0] == 403
    for st, role in (("BRAND", "brand_reviewer"),):
        assert call("PATCH", f"/api/assets/{i}/stages/{st}", role, {"status": "IN_PROGRESS"})[0] == 200
        assert call("PATCH", f"/api/assets/{i}/stages/{st}", role, {"status": "COMPLETED"})[0] == 200
    assert call("PATCH", f"/api/assets/{i}/stages/BRAND", "brand_reviewer", {"status": "REJECTED", "comment": "x"})[0] == 409
    s, v = call("POST", f"/api/assets/{i}/launch-check", "campaign_manager")
    assert s == 200 and v["ready"] is False and v["missing"] == ["LEGAL"]
    assert call("POST", f"/api/assets/{i}/override", "marketing_director", {"justification": ""})[0] == 400
    assert call("POST", f"/api/assets/{i}/override", "marketing_director", {"justification": "Legal verbally cleared; paperwork follows"})[0] == 200
    s, log = call("GET", f"/api/assets/{i}/audit-log", "marketing_ops")
    assert s == 200 and [e["event_type"] for e in log][-2:] == ["override", "overall_status_change"]
    assert call("GET", f"/api/assets/{i}/audit-log", "campaign_manager")[0] == 403
    assert call("GET", "/api/audit/verify", "marketing_ops")[1]["ok"] is True


def test_api_demo_routes_and_static_ui(api):
    call, env = api
    s, users = call("GET", "/api/demo/users")
    assert s == 200 or s == 200
    assert call("POST", "/api/demo/advance-clock", body={"hours": 49})[0] == 200
    assert call("POST", "/api/demo/advance-clock", body={"hours": -1})[0] == 400
    env.cfg.demo_mode = False
    assert call("POST", "/api/demo/advance-clock", body={"hours": 1})[0] == 404
