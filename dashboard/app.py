import importlib
import inspect
import os
import sys
import threading
import time
from copy import deepcopy
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

load_dotenv(ROOT_DIR / ".env")

DEFAULT_STEPS = [
    {"key": "testing", "label": "Testing", "status": "pending", "detail": ""},
    {"key": "root_cause", "label": "Root cause", "status": "pending", "detail": ""},
    {"key": "patch", "label": "Patch", "status": "pending", "detail": ""},
    {"key": "pr_created", "label": "PR created", "status": "pending", "detail": ""},
]

STEP_ALIASES = {
    "testing": "testing",
    "browser": "testing",
    "root_cause": "root_cause",
    "root cause": "root_cause",
    "patch": "patch",
    "pr_created": "pr_created",
    "pr created": "pr_created",
    "pr": "pr_created",
}


class RunTracker:
    """Thread-safe state store for the active GhostQA run."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self._state = {
                "run_state": "idle",
                "app_url": "http://localhost:3000",
                "repo": os.getenv("TARGET_REPO", "owner/repo"),
                "steps": deepcopy(DEFAULT_STEPS),
                "bug_report": None,
                "pr_url": None,
                "pr_status": None,
                "error_message": None,
            }

    def snapshot(self) -> dict:
        with self._lock:
            return deepcopy(self._state)

    def start(self, app_url: str, repo: str) -> bool:
        with self._lock:
            if self._state["run_state"] == "running":
                return False
            self._state = {
                "run_state": "running",
                "app_url": app_url,
                "repo": repo,
                "steps": deepcopy(DEFAULT_STEPS),
                "bug_report": None,
                "pr_url": None,
                "pr_status": None,
                "error_message": None,
            }
            self._state["steps"][0]["status"] = "in_progress"
            return True

    def update_step(self, step_name: str, status: str, detail: str = "") -> None:
        key = STEP_ALIASES.get(step_name.strip().lower(), step_name)
        with self._lock:
            for step in self._state["steps"]:
                if step["key"] == key:
                    step["status"] = status
                    if detail:
                        step["detail"] = detail
                    break

    def complete(
        self,
        bug_report: dict | None = None,
        pr_url: str | None = None,
        pr_status: str | None = "open",
    ) -> None:
        with self._lock:
            for step in self._state["steps"]:
                if step["status"] in ("pending", "in_progress"):
                    step["status"] = "done"
            self._state["run_state"] = "completed"
            self._state["bug_report"] = bug_report
            self._state["pr_url"] = pr_url
            self._state["pr_status"] = pr_status

    def fail(self, message: str) -> None:
        with self._lock:
            for step in self._state["steps"]:
                if step["status"] == "in_progress":
                    step["status"] = "error"
                    step["detail"] = message
                    break
            self._state["run_state"] = "error"
            self._state["error_message"] = message


def _invoke_pipeline(tracker: RunTracker, app_url: str, repo: str) -> None:
    try:
        pipeline_mod = importlib.import_module("agents.pipeline")
        run_fn = getattr(pipeline_mod, "run", None)
        if run_fn is None:
            raise AttributeError("agents.pipeline.run is not defined")

        def on_step(step_name: str, status: str = "in_progress", detail: str = "") -> None:
            tracker.update_step(step_name, status, detail)

        sig = inspect.signature(run_fn)
        kwargs: dict = {}
        params = sig.parameters
        if "app_url" in params:
            kwargs["app_url"] = app_url
        if "repo" in params:
            kwargs["repo"] = repo
        elif "target_repo" in params:
            kwargs["target_repo"] = repo
        if "status_callback" in params:
            kwargs["status_callback"] = on_step
        elif "on_step" in params:
            kwargs["on_step"] = on_step

        if kwargs:
            result = run_fn(**kwargs)
        else:
            result = run_fn(app_url, repo)

        if isinstance(result, dict):
            bug_report = result.get("bug_report") or (
                result if {"id", "title", "error"}.issubset(result.keys()) else None
            )
            pr_url = result.get("pr_url") or result.get("url")
            pr_status = result.get("pr_status", "open" if pr_url else None)
            tracker.complete(bug_report=bug_report, pr_url=pr_url, pr_status=pr_status)
        elif isinstance(result, str):
            tracker.complete(pr_url=result, pr_status="open")
        else:
            tracker.complete()
    except ModuleNotFoundError as exc:
        if "agents.pipeline" in str(exc):
            tracker.fail(
                "agents.pipeline is not available yet. Merge Member 1's agent pipeline or enable Simulation mode."
            )
        else:
            tracker.fail(str(exc))
    except Exception as exc:  # noqa: BLE001
        tracker.fail(str(exc))


def _simulate_pipeline(tracker: RunTracker, app_url: str, repo: str) -> None:
    """Fallback dry-run simulation for UI rehearsal before Member 1 & 2 merge."""
    stages = [
        ("testing", f"Browser agent reproduced negative cart total on {app_url}"),
        ("root_cause", "Identified unguarded coupon stacking in cartController.js"),
        ("patch", "Generated minimal fix clamping discount and blocking duplicate SAVE1000"),
        ("pr_created", f"Opened PR on {repo} with labels bug, ghostqa-verified"),
    ]
    for key, detail in stages:
        tracker.update_step(key, "in_progress", detail)
        time.sleep(0.5)
        tracker.update_step(key, "done", detail)

    sample_report = {
        "id": "cart-negative-total-001",
        "title": "Prevent negative cart total when stacking SAVE1000 coupon",
        "steps": [
            f"Open {app_url}",
            "Click Add to Cart on T-shirt (Rs 500)",
            "Apply coupon code SAVE1000 twice",
            "Observe cart total becomes negative (-1500)",
            "Click Checkout and observe HTTP 500: Cannot charge negative amount",
        ],
        "error": "HTTP 500: Cannot charge negative amount",
        "file_path": "demo-app/src/controllers/cartController.js",
        "markdown_summary": (
            "Stacking `SAVE1000` allows `discountAmount` to exceed `subtotal`, "
            "making `finalTotal` negative and causing `checkout()` to throw HTTP 500."
        ),
    }
    clean_repo = repo.strip("/") or "owner/repo"
    tracker.complete(
        bug_report=sample_report,
        pr_url=f"https://github.com/{clean_repo}/pull/1",
        pr_status="open",
    )


def create_app() -> Flask:
    app = Flask(__name__)
    tracker = RunTracker()
    app.extensions["run_tracker"] = tracker

    @app.get("/")
    def index():
        return render_template(
            "index.html",
            default_app_url="http://localhost:3000",
            default_repo=os.getenv("TARGET_REPO", "owner/repo"),
        )

    @app.post("/run")
    def start_run():
        payload = request.get_json(silent=True) or request.form.to_dict() or {}
        app_url = str(payload.get("app_url", "")).strip()
        repo = str(payload.get("repo", "")).strip()
        simulate = str(payload.get("simulate", "")).lower() in ("true", "1", "yes", "on")

        if not app_url or not repo:
            return jsonify({"error": "Both app_url and repo are required."}), 400

        if not tracker.start(app_url=app_url, repo=repo):
            return jsonify({"error": "A GhostQA run is already in progress."}), 409

        target_fn = _simulate_pipeline if simulate else _invoke_pipeline
        thread = threading.Thread(target=target_fn, args=(tracker, app_url, repo), daemon=True)
        thread.start()

        return jsonify({"message": "Run started", "status": tracker.snapshot()}), 202

    @app.get("/status")
    def get_status():
        return jsonify(tracker.snapshot())

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("DASHBOARD_PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
