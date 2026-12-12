"""Root-cause analysis agent that maps browser findings to a schema-compliant bug report."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable

from agents import call_llm, extract_json
from agents.prompts import ROOT_CAUSE_AGENT_SYSTEM_PROMPT, build_root_cause_prompt

LLMCallback = Callable[[str, str], str]

DEFAULT_SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schemas" / "bug_report.json"

_STACK_FILE_RE = re.compile(
    r"(?P<path>(?:[A-Za-z0-9_.-]+[/\\])*[A-Za-z0-9_.-]+\.(?:js|ts|jsx|tsx|py))"
    r"(?::(?P<line>\d+)(?::\d+)?)?"
)

_KNOWN_DEMO_PATHS = {
    "cartController.js": "demo-app/src/controllers/cartController.js",
    "cart.js": "demo-app/src/routes/cart.js",
    "server.js": "demo-app/server.js",
}


def load_bug_report_schema(schema_path: Path | None = None) -> dict[str, Any] | None:
    """Load ``schemas/bug_report.json`` if it exists on disk."""
    path = schema_path or DEFAULT_SCHEMA_PATH
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def extract_file_hint(
    browser_output: dict[str, Any],
    candidate_files: list[str] | None = None,
) -> str | None:
    """Infer the likely broken file path from error stacks or URLs."""
    text_blobs = [
        str(browser_output.get("error_message", "")),
        *(str(err) for err in browser_output.get("console_errors", [])),
        *(str(err.get("body", "")) for err in browser_output.get("http_errors", [])),
    ]
    combined = "\n".join(text_blobs)

    for match in _STACK_FILE_RE.finditer(combined):
        raw_path = match.group("path").replace("\\", "/")
        if "node_modules/" in raw_path:
            continue
        basename = Path(raw_path).name

        if candidate_files:
            for candidate in candidate_files:
                normalized = candidate.replace("\\", "/")
                if normalized.endswith(raw_path) or Path(normalized).name == basename:
                    return normalized

        if basename in _KNOWN_DEMO_PATHS and "/" not in raw_path:
            return _KNOWN_DEMO_PATHS[basename]
        return raw_path

    failing_url = str(browser_output.get("failing_url", "")).lower()
    if "/cart" in failing_url or "/checkout" in failing_url or "/coupon" in failing_url:
        return _KNOWN_DEMO_PATHS["cartController.js"]

    return None


def _slugify_bug_id(raw_id: str) -> str:
    slug = re.sub(r"[^a-z0-9-]+", "-", raw_id.lower()).strip("-")
    return (slug[:32].strip("-") or "detected-bug")


def _normalize_report(
    report: dict[str, Any],
    browser_output: dict[str, Any],
    file_hint: str | None,
) -> dict[str, Any]:
    """Ensure every required bug_report.json field exists and has valid types."""
    steps = report.get("steps") or browser_output.get("steps") or []
    if not isinstance(steps, list):
        steps = [str(steps)]

    error = str(
        report.get("error")
        or browser_output.get("error_message")
        or "Application error detected during automated exploration."
    ).strip()

    title = str(report.get("title") or "Fix application error").strip()
    raw_id = str(report.get("id") or title)
    file_path = str(report.get("file_path") or file_hint or "").strip()
    if not file_path:
        raise ValueError(
            "Root-cause agent could not determine target file_path from error output."
        )

    markdown_summary = str(report.get("markdown_summary") or "").strip()
    if not markdown_summary:
        markdown_summary = (
            f"## Summary\n{title}\n\n"
            f"## Root Cause\nDetected `{error}` impacting `{file_path}`."
        )

    return {
        "id": _slugify_bug_id(raw_id),
        "title": title,
        "steps": [str(step) for step in steps],
        "error": error,
        "file_path": file_path.replace("\\", "/"),
        "markdown_summary": markdown_summary,
    }


def analyze(
    browser_output: dict[str, Any],
    candidate_files: list[str] | None = None,
    schema_path: Path | None = None,
    llm_fn: LLMCallback | None = None,
) -> dict[str, Any]:
    """Turn ``browser_agent.run()`` output into a validated bug report dictionary."""
    file_hint = extract_file_hint(browser_output, candidate_files=candidate_files)
    schema = load_bug_report_schema(schema_path)
    user_prompt = build_root_cause_prompt(
        browser_output=browser_output,
        candidate_files=candidate_files,
        schema_template=schema,
    )

    if llm_fn is not None:
        raw_response = llm_fn(ROOT_CAUSE_AGENT_SYSTEM_PROMPT, user_prompt)
    else:
        raw_response = call_llm(
            system_prompt=ROOT_CAUSE_AGENT_SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )

    parsed = extract_json(raw_response)
    return _normalize_report(parsed, browser_output=browser_output, file_hint=file_hint)
