"""HTTP layer: JSON REST API plus the static web UI. Standard library only (no web framework).

Each request opens its own StageGate (and SQLite connection) so threads never share state.
The shared Clock lives on the server so the demo 'advance time' control affects every request.
"""
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .clock import Clock
from .config import Config
from .errors import NotFound, StageGateError, ValidationError
from .service import StageGate

WEB = Path(__file__).parent / "web"
ROUTES = []


def route(method, pattern):
    def deco(fn):
        ROUTES.append((method, re.compile(f"^{pattern}$"), fn))
        return fn
    return deco


def make_handler(cfg: Config, clock: Clock):
    def sg() -> StageGate:
        return StageGate(cfg, clock)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

        def _send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body, indent=2).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 100_000:
                raise ValidationError("request body too large")
            if not n:
                return {}
            try:
                data = json.loads(self.rfile.read(n))
            except json.JSONDecodeError as exc:
                raise ValidationError(f"invalid JSON: {exc}") from exc
            if not isinstance(data, dict):
                raise ValidationError("JSON body must be an object")
            return data

        def _dispatch(self, method):
            path = self.path.split("?")[0]
            if method == "GET" and not path.startswith("/api/"):
                f = WEB / ("index.html" if path in ("/", "") else path.lstrip("/"))
                if f.is_file() and WEB in f.resolve().parents:
                    ctype = {"html": "text/html", "js": "text/javascript", "css": "text/css"}.get(f.suffix[1:], "text/plain")
                    return self._send(200, f.read_bytes(), ctype + "; charset=utf-8")
                return self._send(404, {"error": "not found"})
            try:
                for m, pat, fn in ROUTES:
                    mt = pat.match(path)
                    if m == method and mt:
                        app = sg()
                        try:
                            token = (self.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
                            user = None if fn.public else app.access.authenticate(token)
                            out = fn(app, user, self._body() if method in ("POST", "PATCH") else {}, *mt.groups())
                            return self._send(200, out)
                        finally:
                            app.conn.close()
                raise NotFound(f"no route {method} {path}")
            except StageGateError as exc:
                return self._send(exc.status, {"error": type(exc).__name__, "message": str(exc)})
            except Exception as exc:  # noqa: BLE001
                sys.stderr.write(f"internal error: {exc!r}\n")
                return self._send(500, {"error": "InternalError", "message": "unexpected error"})

        def do_GET(self): self._dispatch("GET")
        def do_POST(self): self._dispatch("POST")
        def do_PATCH(self): self._dispatch("PATCH")

    return Handler


def public(fn):
    fn.public = True
    return fn


def _auth(fn):
    fn.public = getattr(fn, "public", False)
    return fn


@route("GET", "/api/me")
@_auth
def me(app, user, body): return user.__dict__

@route("POST", "/api/assets/suggest-flags")
@_auth
def suggest(app, user, body): return app.suggest(user, body.get("text"))

@route("POST", "/api/assets")
@_auth
def register(app, user, body):
    return app.register_asset(user, body.get("title"), body.get("type"), body.get("regions"),
                              body.get("flags", {}), body.get("ai_suggestion"))

@route("GET", "/api/assets")
@_auth
def list_assets(app, user, body): return app.list_assets(user)

@route("GET", r"/api/assets/(\d+)")
@_auth
def get_asset(app, user, body, i): return app.get_asset(user, int(i))

@route("PATCH", r"/api/assets/(\d+)/stages/([A-Z]+)")
@_auth
def stage(app, user, body, i, st): return app.update_stage(user, int(i), st, body.get("status"), body.get("comment"))

@route("POST", r"/api/assets/(\d+)/launch-check")
@_auth
def launch(app, user, body, i): return app.launch_check(user, int(i))

@route("POST", r"/api/assets/(\d+)/override")
@_auth
def override(app, user, body, i): return app.override(user, int(i), body.get("justification"))

@route("POST", r"/api/assets/(\d+)/resubmit")
@_auth
def resubmit(app, user, body, i): return app.resubmit(user, int(i), body.get("title"), body.get("regions"), body.get("flags"))

@route("GET", r"/api/assets/(\d+)/audit-log")
@_auth
def audit_log(app, user, body, i): return app.audit_log(user, int(i))

@route("GET", r"/api/assets/(\d+)/determination")
@_auth
def determination(app, user, body, i): return app.explain_determination(int(i))

@route("GET", "/api/audit/verify")
@_auth
def verify(app, user, body): return app.verify_audit(user)

@route("GET", "/api/notifications")
@_auth
def notifications(app, user, body): return app.notifications(user)

@route("GET", "/api/tasks")
@_auth
def tasks(app, user, body): return app.my_tasks(user)

@route("POST", "/api/admin/sweep")
@_auth
def sweep(app, user, body): return app.run_sweep(user)


# ---- demo-only routes (STAGEGATE_DEMO=1). They exist so a reviewer can try every role locally. ----
@route("GET", "/api/demo/users")
@public
def demo_users(app, user, body):
    if not app.cfg.demo_mode:
        raise NotFound("demo mode disabled")
    p = Path(app.cfg.state_dir) / "demo_tokens.json"
    return json.loads(p.read_text()) if p.exists() else {}

@route("POST", "/api/demo/advance-clock")
@public
def demo_clock(app, user, body):
    if not app.cfg.demo_mode:
        raise NotFound("demo mode disabled")
    hours = float(body.get("hours", 0))
    if not 0 < hours <= 24 * 30:
        raise ValidationError("hours must be between 0 and 720")
    app.clock.advance(hours)
    return {"now": app._now()}


def serve(cfg: Config | None = None):
    cfg = cfg or Config()
    app = StageGate(cfg)
    ensure_seeded(app, cfg)
    clock = Clock()
    httpd = ThreadingHTTPServer((cfg.host, cfg.port), make_handler(cfg, clock))
    print(f"StageGate running at http://{cfg.host}:{cfg.port}  (demo_mode={cfg.demo_mode})")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")


def ensure_seeded(app: StageGate, cfg: Config):
    """First run: publish rules v1 and, in demo mode, create one demo user per role."""
    import stat
    if not app.conn.execute("SELECT 1 FROM rules_versions").fetchone():
        rules_file = Path(__file__).resolve().parents[2] / "rules" / "rules_v1.json"
        table = json.loads(rules_file.read_text())
        app.rules.publish(table, "system")
        app.conn.commit()
    if cfg.demo_mode and not app.conn.execute("SELECT 1 FROM users").fetchone():
        tokens = app.seed_users()
        p = Path(cfg.state_dir) / "demo_tokens.json"
        p.write_text(json.dumps(tokens, indent=2))
        p.chmod(stat.S_IRUSR | stat.S_IWUSR)
