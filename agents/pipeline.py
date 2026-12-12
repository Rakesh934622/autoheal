"""End-to-end GhostQA pipeline connecting AI agents to the GitHub Auto-PR Bridge."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from agents import browser_agent, patch_agent, root_cause_agent
from bridge import github_pr

StatusCallback = Callable[[list[dict[str, str]]], None]


def _record_status(
    status_list: list[dict[str, str]],
    step: str,
    state: str,
    detail: str,
    callback: StatusCallback | None = None,
) -> None:
    """Append or update a pipeline step entry and notify any dashboard listener."""
    entry = {
        "step": step,
        "status": state,
        "detail": detail,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    for idx, existing in enumerate(status_list):
        if existing["step"] == step:
            status_list[idx] = entry
            break
    else:
        status_list.append(entry)

    if callback is not None:
        callback(list(status_list))


def _unpack_file_content(result: Any) -> str:
    """Support bridges returning either ``str`` or ``(content, sha)``."""
    if isinstance(result, tuple):
        return str(result[0])
    if isinstance(result, dict) and "content" in result:
        return str(result["content"])
    return str(result)


def _unpack_pr_url(result: Any) -> str:
    """Support bridges returning either a PR URL string or a result dict."""
    if isinstance(result, dict):
        return str(result.get("pr_url") or result.get("html_url") or result.get("url") or "")
    return str(result)


def run(
    app_url: str,
    repo_name: str,
    max_steps: int = 15,
    headless: bool = True,
    status_callback: StatusCallback | None = None,
) -> dict[str, Any]:
    """Execute the full GhostQA flow and return status updates, bug report, and PR URL."""
    status_list: list[dict[str, str]] = []
    current_step = "browser_agent"

    try:
        # 1. Browser agent
        _record_status(
            status_list,
            "browser_agent",
            "running",
            f"Testing {app_url} with Playwright Vision-Action agent.",
            status_callback,
        )
        browser_output = browser_agent.run(
            app_url=app_url,
            max_steps=max_steps,
            headless=headless,
        )
        if not browser_output.get("bug_found"):
            _record_status(
                status_list,
                "browser_agent",
                "done",
                "Exploration completed; no bugs detected.",
                status_callback,
            )
            return {
                "bug_found": False,
                "status_list": status_list,
                "browser_output": browser_output,
                "bug_report": None,
                "pr_url": None,
            }
        _record_status(
            status_list,
            "browser_agent",
            "done",
            f"Bug found at {browser_output.get('failing_url')}.",
            status_callback,
        )

        # 2. Root-cause agent
        current_step = "root_cause_agent"
        _record_status(
            status_list,
            "root_cause_agent",
            "running",
            "Analyzing errors and building bug report JSON.",
            status_callback,
        )
        bug_report = root_cause_agent.analyze(browser_output)
        _record_status(
            status_list,
            "root_cause_agent",
            "done",
            f"Identified {bug_report['file_path']} ({bug_report['id']}).",
            status_callback,
        )

        # 3. Fetch broken file from GitHub
        current_step = "fetch_file"
        _record_status(
            status_list,
            "fetch_file",
            "running",
            f"Fetching {bug_report['file_path']} from {repo_name}.",
            status_callback,
        )
        raw_file = github_pr.get_file_content(repo_name, bug_report["file_path"])
        broken_code = _unpack_file_content(raw_file)
        _record_status(
            status_list,
            "fetch_file",
            "done",
            f"Fetched {len(broken_code)} characters from {bug_report['file_path']}.",
            status_callback,
        )

        # 4. Patch agent
        current_step = "patch_agent"
        _record_status(
            status_list,
            "patch_agent",
            "running",
            "Generating fixed source file with coding LLM.",
            status_callback,
        )
        fixed_code = patch_agent.generate_patch(broken_code, bug_report)
        _record_status(
            status_list,
            "patch_agent",
            "done",
            "Generated patched file text.",
            status_callback,
        )

        # 5. Open PR via GitHub Bridge
        current_step = "create_auto_pr"
        _record_status(
            status_list,
            "create_auto_pr",
            "running",
            f"Opening GitHub PR on {repo_name}.",
            status_callback,
        )
        pr_result = github_pr.create_auto_pr(repo_name, bug_report, fixed_code)
        pr_url = _unpack_pr_url(pr_result)
        _record_status(
            status_list,
            "create_auto_pr",
            "done",
            f"Opened PR: {pr_url}",
            status_callback,
        )

        return {
            "bug_found": True,
            "status_list": status_list,
            "browser_output": browser_output,
            "bug_report": bug_report,
            "pr_url": pr_url,
        }

    except Exception as exc:
        _record_status(
            status_list,
            current_step,
            "failed",
            str(exc),
            status_callback,
        )
        raise
