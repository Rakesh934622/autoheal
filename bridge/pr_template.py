"""Markdown PR description builder for GhostQA Auto-PR Bridge."""

from __future__ import annotations

import difflib
from typing import Any


def build_code_diff(file_path: str, old_code: str, new_code: str) -> str:
    """Return a unified diff string comparing old_code and new_code."""
    diff_lines = difflib.unified_diff(
        old_code.splitlines(keepends=True),
        new_code.splitlines(keepends=True),
        fromfile=f"a/{file_path}",
        tofile=f"b/{file_path}",
    )
    diff_text = "".join(diff_lines).strip()
    return diff_text if diff_text else "No diff changes detected."


def build_pr_body(
    bug_report: dict[str, Any],
    file_path: str,
    old_code: str,
    new_code: str,
) -> str:
    """Build the full Markdown PR body with summary, root cause, steps, diff, and footer."""
    summary = bug_report.get("markdown_summary") or bug_report.get("title", "Automated bug fix.")
    root_cause = bug_report.get("error") or bug_report.get("root_cause", "Not provided.")
    steps = bug_report.get("steps") or []

    if steps:
        steps_md = "\n".join(f"{idx}. {step}" for idx, step in enumerate(steps, start=1))
    else:
        steps_md = "1. Not provided."

    diff_text = build_code_diff(file_path, old_code, new_code)

    return (
        "## Summary and Root Cause\n"
        f"{summary}\n\n"
        f"**Error / Root Cause:** `{root_cause}`\n\n"
        "## Reproduction Steps\n"
        f"{steps_md}\n\n"
        "## Suggested Code Patch\n"
        "```diff\n"
        f"{diff_text}\n"
        "```\n\n"
        "---\n"
        "Verified by GhostQA Browser Agent\n"
    )
