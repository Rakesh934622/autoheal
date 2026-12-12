"""Core GitHub Auto-PR Bridge functions with templates, labels, and error handling."""

from __future__ import annotations

import os
import uuid
from typing import Any

from github import Auth, Github, GithubException

from bridge.errors import FileNotFoundInRepo, TokenError
from bridge.pr_template import build_pr_body

PR_LABELS: dict[str, str] = {
    "bug": "d73a4a",
    "ghostqa-verified": "0e8a16",
}


def _get_github_client() -> Github:
    """Create an authenticated PyGithub client from GITHUB_TOKEN."""
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        raise TokenError("GITHUB_TOKEN environment variable is missing or empty.")
    return Github(auth=Auth.Token(token))


def _get_repo(client: Github, repo_name: str):
    """Fetch repository and translate authentication errors."""
    try:
        return client.get_repo(repo_name)
    except GithubException as exc:
        if exc.status == 401:
            raise TokenError("GITHUB_TOKEN is invalid or expired.") from exc
        raise


def _find_open_pr_for_bug(repo, bug_id: str) -> str | None:
    """Return the HTML URL of an existing open PR for bug_id, if one exists."""
    prefix = f"ghostqa/fix-{bug_id}"
    for pr in repo.get_pulls(state="open", base="main"):
        head_ref = getattr(getattr(pr, "head", None), "ref", "")
        if head_ref == prefix or head_ref.startswith(f"{prefix}-"):
            return pr.html_url
    return None


def _create_unique_branch(repo, bug_id: str, base_sha: str) -> str:
    """Create ghostqa/fix-<bug_id>, adding a short unique suffix if it already exists."""
    base_branch = f"ghostqa/fix-{bug_id}"
    candidate = base_branch
    for attempt in range(5):
        try:
            repo.create_git_ref(ref=f"refs/heads/{candidate}", sha=base_sha)
            return candidate
        except GithubException as exc:
            if exc.status == 422 and attempt < 4:
                candidate = f"{base_branch}-{uuid.uuid4().hex[:4]}"
                continue
            raise
    return candidate


def _ensure_labels(repo, labels: dict[str, str]) -> list[str]:
    """Ensure required labels exist on the repository and return their names."""
    existing = {label.name for label in repo.get_labels()}
    for name, color in labels.items():
        if name not in existing:
            repo.create_label(name=name, color=color)
    return list(labels.keys())


def get_file_content(repo_name: str, file_path: str) -> str:
    """Return decoded text content of a file from the main branch."""
    client = _get_github_client()
    repo = _get_repo(client, repo_name)
    try:
        content_file = repo.get_contents(file_path, ref="main")
    except GithubException as exc:
        if exc.status == 404:
            raise FileNotFoundInRepo(
                f"File '{file_path}' not found in '{repo_name}' on branch 'main'."
            ) from exc
        if exc.status == 401:
            raise TokenError("GITHUB_TOKEN is invalid or expired.") from exc
        raise
    return content_file.decoded_content.decode("utf-8")


def create_auto_pr(
    repo_name: str,
    file_path: str,
    fixed_code: str,
    bug_report: dict[str, Any],
) -> str:
    """Create a fix branch from main, commit patched code, open a labeled PR, and return its URL."""
    client = _get_github_client()
    repo = _get_repo(client, repo_name)

    bug_id = str(bug_report["id"])
    title = bug_report.get("title", f"Fix bug {bug_id}")

    existing_pr_url = _find_open_pr_for_bug(repo, bug_id)
    if existing_pr_url:
        return existing_pr_url

    try:
        main_file = repo.get_contents(file_path, ref="main")
    except GithubException as exc:
        if exc.status == 404:
            raise FileNotFoundInRepo(
                f"File '{file_path}' not found in '{repo_name}' on branch 'main'."
            ) from exc
        if exc.status == 401:
            raise TokenError("GITHUB_TOKEN is invalid or expired.") from exc
        raise

    old_code = main_file.decoded_content.decode("utf-8")

    main_ref = repo.get_git_ref("heads/main")
    main_sha = main_ref.object.sha
    branch_name = _create_unique_branch(repo, bug_id, main_sha)

    branch_file = repo.get_contents(file_path, ref=branch_name)
    repo.update_file(
        path=file_path,
        message=f"fix: {title} ({bug_id})",
        content=fixed_code,
        sha=branch_file.sha,
        branch=branch_name,
    )

    pr_body = build_pr_body(
        bug_report=bug_report,
        file_path=file_path,
        old_code=old_code,
        new_code=fixed_code,
    )
    pr = repo.create_pull(
        title=f"[GhostQA] {title}",
        body=pr_body,
        head=branch_name,
        base="main",
    )

    label_names = _ensure_labels(repo, PR_LABELS)
    pr.add_to_labels(*label_names)

    return pr.html_url
