"""Prompt templates and builders for GhostQA's browser, root-cause, and patch agents."""

from __future__ import annotations

import json
from typing import Any

VISION_AGENT_SYSTEM_PROMPT = """\
You are GhostQA's Vision-Action QA Agent testing a web store application.
Given the current page screenshot, URL, previous steps, and any captured errors,
decide the single next UI action to uncover functional bugs (such as adding items,
applying or stacking promo/coupon codes like SAVE1000, checking totals for negative
values, and attempting checkout).

Respond ONLY with a valid JSON object matching this exact schema:
{
  "action": "click" | "type" | "done",
  "selector": "CSS selector or Playwright text selector (required for click/type)",
  "text": "string to type (required only when action is type)",
  "reason": "clear human-readable description of this step",
  "bug_found": false,
  "bug_summary": "short description if a visual or functional bug is visible on screen"
}

Rules:
- Keep selectors specific and standard (e.g., "#coupon-code", "button:has-text('Apply')", "text=Checkout").
- Never repeat the exact same failing selector twice in a row.
- Set "bug_found": true and "action": "done" if the screenshot clearly shows a bug (for example, a negative cart total or an error screen).
"""

ROOT_CAUSE_AGENT_SYSTEM_PROMPT = """\
You are GhostQA's Root-Cause Analysis Agent.
Given the browser agent's reproduction steps, captured error messages, failing URL,
and optional repository file list, determine the most likely broken source file and
produce a structured bug report JSON.

Respond ONLY with a valid JSON object containing these exact keys:
{
  "id": "short-kebab-case-bug-id",
  "title": "Concise bug title",
  "steps": ["step 1", "step 2"],
  "error": "Primary error message or HTTP status/stack summary",
  "file_path": "relative/path/to/broken_file",
  "markdown_summary": "## Summary\\n...\\n\\n## Root Cause\\n..."
}

Rules:
- Prefer exact file paths extracted from stack traces or the provided repository file list.
- Keep "id" lowercase alphanumeric with hyphens only (max 32 chars) so it is safe for git branch names.
- Make "markdown_summary" concise, technical, and ready to embed in a GitHub PR description.
"""

PATCH_AGENT_SYSTEM_PROMPT = """\
You are GhostQA's Automated Patch Agent.
Given a bug report and the full contents of the broken source file, fix the root cause
cleanly without breaking existing APIs, exports, or unrelated behavior.

Rules:
- Return ONLY the complete fixed file contents.
- Do NOT include markdown code fences (```), explanations, diffs, or commentary.
- Preserve existing formatting, comments, imports, and function signatures where possible.
- Handle edge cases defensively (for example, preventing negative totals or rejecting invalid/duplicate coupon stacking).
"""


def build_vision_prompt(
    current_url: str,
    steps: list[str],
    console_errors: list[str],
    http_errors: list[dict[str, Any]],
) -> str:
    """Format the per-step context passed to the Vision-Action LLM."""
    steps_text = "\n".join(f"{i + 1}. {s}" for i, s in enumerate(steps)) or "None yet"
    return (
        f"Current URL: {current_url}\n"
        f"Previous steps:\n{steps_text}\n\n"
        f"Captured console errors: {json.dumps(console_errors)}\n"
        f"Captured HTTP >=500 errors: {json.dumps(http_errors)}\n\n"
        "Inspect the screenshot and return the next JSON action."
    )


def build_root_cause_prompt(
    browser_output: dict[str, Any],
    candidate_files: list[str] | None = None,
    schema_template: dict[str, Any] | None = None,
) -> str:
    """Format browser findings into a prompt for the Root-Cause LLM."""
    parts = [
        "Browser agent findings:",
        json.dumps(browser_output, indent=2),
    ]
    if candidate_files:
        parts.append("Repository files:\n" + "\n".join(candidate_files))
    if schema_template:
        parts.append(
            "Target JSON schema:\n" + json.dumps(schema_template, indent=2)
        )
    parts.append("Return ONLY the bug report JSON object.")
    return "\n\n".join(parts)


def build_patch_prompt(broken_file_text: str, bug_report: dict[str, Any]) -> str:
    """Format the bug report and broken source file for the coding LLM."""
    return (
        f"Bug Report:\n{json.dumps(bug_report, indent=2)}\n\n"
        f"Broken File ({bug_report.get('file_path', 'unknown')}):\n"
        f"---\n{broken_file_text}\n---\n\n"
        "Return ONLY the complete fixed source file."
    )
