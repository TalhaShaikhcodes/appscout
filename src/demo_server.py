"""
demo_server.py  —  AppScout live-demo backend

Serves the ENTIRE project root as static files (index.html, data/, etc.)
AND provides a minimal REST API that runs the real AppScout pipeline.

Secrets stay on the server.  The frontend never sees API keys.

Usage (from project root):
    .venv\\Scripts\\python.exe src/demo_server.py

Then open:  http://localhost:8080
"""

import json
import os
import sys
import threading
import traceback
import uuid
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

# ── Project root is the parent of this file's directory ──────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR      = PROJECT_ROOT / "src"

# Put src/ on sys.path so the existing modules import normally
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

# ── Approved app list ─────────────────────────────────────────────────────────
APPS_FILE     = PROJECT_ROOT / "data" / "apps.json"
DEMO_DIR      = PROJECT_ROOT / "data" / "demo_runs"
DEMO_DIR.mkdir(parents=True, exist_ok=True)

_APPS: list[dict] = json.loads(APPS_FILE.read_text(encoding="utf-8"))
APPROVED_APPS: dict[str, dict] = {a["app"]: a for a in _APPS}

# ── In-memory run registry ────────────────────────────────────────────────────
_RUNS: dict[str, dict] = {}
_RUNS_LOCK = threading.Lock()


# ── Run state helpers ─────────────────────────────────────────────────────────

def _run_state(run_id: str, app: str) -> dict:
    return {
        "run_id":        run_id,
        "app":           app,
        "stage":         "starting",
        "status":        "starting",
        "message":       "Initialising pipeline…",
        "first_pass":    None,
        "verification":  None,
        "deterministic": None,
        "final":         None,
        "error":         None,
    }


def _update(run_id: str, **kwargs):
    with _RUNS_LOCK:
        _RUNS[run_id].update(kwargs)


def _save(run_id: str, name: str, data: dict):
    run_dir = DEMO_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / name).write_text(
        json.dumps(data, indent=2, default=str), encoding="utf-8"
    )


# ── Deterministic verifier shim ───────────────────────────────────────────────
# Builds a verify_record(record) → dict wrapper using the individual check
# functions that the module definitely exports.

def _make_det_verify():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "deterministic_verifier", SRC_DIR / "deterministic_verifier.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    if hasattr(mod, "verify_record"):
        return mod.verify_record

    # Build shim from individual check functions
    def _verify(record: dict) -> dict:
        errs, warns = [], []
        for fn_name, fn_args in [
            ("check_auth",              (record,)),
            ("check_credential_access", (record,)),
            ("check_api",               (record,)),
            ("check_buildability",      (record,)),
        ]:
            fn = getattr(mod, fn_name, None)
            if fn:
                e, w = fn(*fn_args)
                errs.extend(e); warns.extend(w)

        mcp_fn = getattr(mod, "check_mcp", None)
        if mcp_fn:
            errs.extend(mcp_fn(record))

        check_url = getattr(mod, "check_url", None)
        url_checks = []
        if check_url:
            urls = [ev.get("url","") for ev in record.get("evidence",[]) if ev.get("url")]
            for u in urls[:5]:          # cap at 5 for demo speed
                url_checks.append(check_url(u))
            for uc in url_checks:
                if uc.get("status") == "dead":
                    errs.append(f"Evidence URL appears dead: {uc['url']}")
                elif uc.get("status") == "access_denied":
                    warns.append(f"Evidence URL access-denied (403): {uc['url']}")

        return {
            "app":                      record.get("app",""),
            "passes":                   len(errs) == 0,
            "errors":                   errs,
            "warnings":                 warns,
            "url_checks":               url_checks,
            "missing_evidence_topics":  [],
        }

    return _verify


try:
    _DET_VERIFY = _make_det_verify()
except Exception as _e:
    print(f"[demo_server] Warning: could not load deterministic_verifier: {_e}")
    _DET_VERIFY = None


# ── Pipeline worker ───────────────────────────────────────────────────────────

def _build_final(run: dict) -> dict:
    fp  = run.get("first_pass")    or {}
    ver = run.get("verification")  or {}

    checks_by_field = {c["field"]: c for c in ver.get("checks", [])}

    comparison = []
    for f in ["authentication", "credential_access", "api", "mcp", "buildability"]:
        c = checks_by_field.get(f, {})
        comparison.append({
            "field":            f,
            "first_pass_value": c.get("agent_value", "—"),
            "verified_status":  c.get("status", "not_checked"),
            "corrected_value":  c.get("corrected_value"),
            "reason":           c.get("reason", ""),
            "source_url":       c.get("source_url", ""),
        })

    det = run.get("deterministic") or {}
    return {
        "app":               fp.get("app", run.get("app")),
        "category":          fp.get("category", ""),
        "description":       fp.get("description", ""),
        "buildability":      fp.get("buildability", {}),
        "mcp":               fp.get("mcp", {}),
        "credential_access": fp.get("credential_access", {}),
        "api":               fp.get("api", {}),
        "auth_methods":      fp.get("auth_methods", []),
        "comparison":        comparison,
        "det_passes":        det.get("passes"),
        "det_errors":        det.get("errors", []),
        "det_warnings":      det.get("warnings", []),
        "semantic_overall":  ver.get("overall_status", ""),
        "semantic_issues":   ver.get("issues", []),
        "evidence":          fp.get("evidence", []),
        "confidence":        fp.get("confidence", ""),
    }


def _pipeline_worker(run_id: str, app_name: str):
    app_meta = APPROVED_APPS[app_name]

    # ── Stage 1: Research ────────────────────────────────────────────────────
    try:
        _update(run_id, stage="research", status="running",
                message="Research agent searching for official documentation…")

        from researcher import build_research_agent, research_app
        _client, chat = build_research_agent()
        record, _tokens = research_app(
            chat=chat,
            app_name=app_meta["app"],
            category=app_meta["category"],
            website=app_meta["website"],
        )
        fp = record.model_dump()
        _save(run_id, "first_pass.json", fp)
        _update(run_id, stage="research", status="completed",
                message="Research complete.", first_pass=fp)

    except Exception as exc:
        msg = str(exc)
        if any(k in msg for k in ("429", "quota", "RESOURCE_EXHAUSTED", "rate limit")):
            err = ("Agent temporarily rate-limited by Gemini. "
                   "No research result was generated. Try again in a few minutes.")
        else:
            err = f"Research failed: {msg}"
        _update(run_id, stage="research", status="failed", message=err, error=err)
        _save(run_id, "error.json", {"stage": "research", "error": msg,
                                     "traceback": traceback.format_exc()})
        return

    # ── Stage 2: Semantic verification ──────────────────────────────────────
    try:
        _update(run_id, stage="semantic_verification", status="running",
                message="Semantic verifier cross-checking claims against current sources…")

        from verifier import build_verification_agent, verify_record
        _client2, chat2 = build_verification_agent()
        vresult, _ = verify_record(chat=chat2, record=fp)
        vdict = vresult.model_dump()
        _save(run_id, "verification.json", vdict)
        _update(run_id, stage="semantic_verification", status="completed",
                message="Semantic verification complete.", verification=vdict)

    except Exception as exc:
        msg = str(exc)
        if any(k in msg for k in ("429", "quota", "RESOURCE_EXHAUSTED", "rate limit")):
            err = "Semantic verifier temporarily rate-limited. Research completed but verification was not run."
        else:
            err = f"Semantic verification failed: {msg}"
        _update(run_id, stage="semantic_verification", status="failed",
                message=err, error=err)
        _save(run_id, "error.json", {"stage": "semantic_verification", "error": msg,
                                     "traceback": traceback.format_exc()})
        # Continue to deterministic QA even if semantic fails

    # ── Stage 3: Deterministic QA ────────────────────────────────────────────
    try:
        _update(run_id, stage="deterministic_verification", status="running",
                message="Deterministic QA checking schema, URLs, taxonomy and provenance…")

        if _DET_VERIFY is None:
            raise RuntimeError("deterministic_verifier could not be loaded")

        det_result = _DET_VERIFY(fp)
        _save(run_id, "deterministic.json", det_result)
        _update(run_id, stage="deterministic_verification", status="completed",
                message="Deterministic QA complete.", deterministic=det_result)

    except Exception as exc:
        msg = str(exc)
        _update(run_id, stage="deterministic_verification", status="failed",
                message=f"Deterministic QA failed: {msg}", error=f"Deterministic QA failed: {msg}")
        _save(run_id, "error.json", {"stage": "deterministic", "error": msg,
                                     "traceback": traceback.format_exc()})

    # ── Final ────────────────────────────────────────────────────────────────
    with _RUNS_LOCK:
        run_snapshot = dict(_RUNS[run_id])

    final = _build_final(run_snapshot)
    _save(run_id, "final.json", final)
    _update(run_id, stage="complete", status="completed",
            message="Pipeline complete.", final=final)


# ── HTTP handler ──────────────────────────────────────────────────────────────
# We subclass SimpleHTTPRequestHandler to:
#   • intercept /api/* routes for the demo API
#   • fall through to SimpleHTTPRequestHandler for everything else
#     (which correctly serves index.html, data/analysis/*.json, etc.)

class AppScoutHandler(SimpleHTTPRequestHandler):

    # SimpleHTTPRequestHandler uses self.directory (set in __init__) as root.
    # We pass directory=PROJECT_ROOT via the partial() factory below.

    def log_message(self, fmt, *args):
        # Minimal log — show method + path + status
        print(f"  {self.command} {self.path.split('?')[0]} → {args[1] if len(args)>1 else '?'}")

    # ── CORS headers for API responses ────────────────────────────────────────
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin",  "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def _json(self, code: int, data: dict):
        body = json.dumps(data, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type",   "application/json")
        self.send_header("Content-Length", str(len(body)))
        self._cors()
        self.end_headers()
        self.wfile.write(body)

    # ── OPTIONS (preflight) ────────────────────────────────────────────────────
    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    # ── GET ────────────────────────────────────────────────────────────────────
    def do_GET(self):
        parsed = urlparse(self.path)
        path   = parsed.path

        # ── Health check ─────────────────────────────────────────────────────
        if path == "/health":
            self._json(200, {"status": "ok", "service": "appscout"})
            return

        # ── API route: GET /api/run-agent/<run_id> ───────────────────────────
        if path.startswith("/api/run-agent/"):
            run_id = path.split("/")[-1].strip()
            with _RUNS_LOCK:
                run = _RUNS.get(run_id)
            if not run:
                # Return 404 JSON — this also covers the /api/run-agent/ping
                # probe used by the frontend to detect whether demo server is up
                self._json(404, {"error": "run_id not found"})
                return
            self._json(200, dict(run))
            return

        # ── Everything else: static files served from PROJECT_ROOT ───────────
        # SimpleHTTPRequestHandler.do_GET() handles this correctly when
        # self.directory is set to PROJECT_ROOT.
        super().do_GET()

    # ── POST ───────────────────────────────────────────────────────────────────
    def do_POST(self):
        parsed = urlparse(self.path)
        path   = parsed.path.rstrip("/")

        if path == "/api/run-agent":
            length = int(self.headers.get("Content-Length", 0))
            body   = self.rfile.read(length)
            try:
                req = json.loads(body)
            except json.JSONDecodeError:
                self._json(400, {"error": "invalid JSON body"})
                return

            app_name = (req.get("app") or "").strip()
            if not app_name:
                self._json(400, {"error": "app field is required"})
                return

            # Security: only approved apps
            if app_name not in APPROVED_APPS:
                self._json(403, {"error": "app not in approved 100-app research set"})
                return

            run_id = str(uuid.uuid4())
            state  = _run_state(run_id, app_name)
            with _RUNS_LOCK:
                _RUNS[run_id] = state

            t = threading.Thread(
                target=_pipeline_worker,
                args=(run_id, app_name),
                daemon=True,
            )
            t.start()

            self._json(202, {"run_id": run_id, "app": app_name, "status": "starting"})
            return

        self._json(404, {"error": "not found"})


# ── Startup validation ────────────────────────────────────────────────────────

def _validate_and_print():
    required = {
        "index.html":                       PROJECT_ROOT / "index.html",
        "pattern_analysis.json":            PROJECT_ROOT / "data" / "analysis" / "pattern_analysis.json",
        "final_audit_report.json":          PROJECT_ROOT / "data" / "analysis" / "final_audit_report.json",
        "case_study_data.json":             PROJECT_ROOT / "data" / "analysis" / "case_study_data.json",
    }

    print(f"""
AppScout Demo Server
--------------------
Root:  {PROJECT_ROOT}
Port:  {int(os.environ.get("PORT", "8080"))}
Host:  {os.environ.get("HOST", "0.0.0.0")}

Static checks:""")

    missing = []
    for name, path in required.items():
        exists = path.exists()
        print(f"  {'✓' if exists else '✗'} {name}")
        if not exists:
            missing.append(str(path))

    if missing:
        print("\n[ERROR] Missing required files:")
        for m in missing:
            print(f"  {m}")
        sys.exit(1)

    # Validate case_study_data
    cs = json.loads(required["case_study_data.json"].read_text(encoding="utf-8"))
    apps_count = len(cs.get("apps", []))
    print(f"\ncase_study_data.json:")
    for key in ["headline_metrics","top_insights","opportunity_buckets",
                "category_patterns","verification_metrics","human_audit_findings","apps"]:
        present = key in cs
        print(f"  {'✓' if present else '✗'} {key}")
    print(f"  apps: {apps_count}  {'✓' if apps_count == 100 else '⚠ expected 100'}")

    print(f"""
API:
  POST /api/run-agent
  GET  /api/run-agent/<run_id>
  GET  /health

Demo runs:  data/demo_runs/

Open:  http://{os.environ.get("HOST","0.0.0.0")}:{int(os.environ.get("PORT","8080"))}
""")

    return apps_count


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    apps_count = _validate_and_print()

    HOST = os.environ.get("HOST", "0.0.0.0")
    PORT = int(os.environ.get("PORT", "8080"))

    # Use partial to bake directory=PROJECT_ROOT into the handler constructor.
    # SimpleHTTPRequestHandler accepts a `directory` kwarg since Python 3.7.
    handler_factory = partial(AppScoutHandler, directory=str(PROJECT_ROOT))

    server = ThreadingHTTPServer((HOST, PORT), handler_factory)

    print(f"Serving on http://{HOST}:{PORT}  (Ctrl+C to stop)\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
