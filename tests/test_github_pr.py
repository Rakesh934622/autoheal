"""Unit tests for GhostQA GitHub Auto-PR Bridge using mocked PyGithub."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from github import GithubException

from bridge.errors import FileNotFoundInRepo, TokenError
from bridge.github_pr import create_auto_pr, get_file_content


def _make_content_file(text: str, sha: str = "file-sha-123") -> MagicMock:
    mock_file = MagicMock()
    mock_file.decoded_content = text.encode("utf-8")
    mock_file.sha = sha
    return mock_file


def _sample_bug_report() -> dict:
    return {
        "id": "cart-001",
        "title": "Negative cart total when stacking SAVE1000",
        "steps": [
            "Add item worth 500 to cart",
            "Apply coupon SAVE1000 twice",
            "Click checkout",
        ],
        "error": "HTTP 500: Cart total cannot be negative (-500)",
        "file_path": "src/controllers/cartController.js",
        "markdown_summary": "Coupon stacking allows total to drop below zero.",
    }


@pytest.fixture(autouse=True)
def set_github_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_test_token_123")


def test_create_auto_pr_branch_name_template_and_labels() -> None:
    old_code = "const total = subtotal - discount;\n"
    fixed_code = "const total = Math.max(0, subtotal - discount);\n"
    bug_report = _sample_bug_report()

    mock_repo = MagicMock()
    mock_repo.get_pulls.return_value = []
    mock_repo.get_contents.return_value = _make_content_file(old_code)

    main_ref = MagicMock()
    main_ref.object.sha = "main-sha-999"
    mock_repo.get_git_ref.return_value = main_ref

    existing_label = MagicMock()
    existing_label.name = "bug"
    mock_repo.get_labels.return_value = [existing_label]

    mock_pr = MagicMock()
    mock_pr.html_url = "https://github.com/owner/repo/pull/42"
    mock_repo.create_pull.return_value = mock_pr

    mock_client = MagicMock()
    mock_client.get_repo.return_value = mock_repo

    with patch("bridge.github_pr.Github", return_value=mock_client):
        pr_url = create_auto_pr(
            repo_name="owner/repo",
            file_path="src/controllers/cartController.js",
            fixed_code=fixed_code,
            bug_report=bug_report,
        )

    assert pr_url == "https://github.com/owner/repo/pull/42"
    mock_repo.create_git_ref.assert_called_once_with(
        ref="refs/heads/ghostqa/fix-cart-001",
        sha="main-sha-999",
    )
    mock_repo.create_label.assert_called_once_with(
        name="ghostqa-verified",
        color="0e8a16",
    )
    mock_pr.add_to_labels.assert_called_once_with("bug", "ghostqa-verified")

    pr_kwargs = mock_repo.create_pull.call_args.kwargs
    assert pr_kwargs["title"] == "[GhostQA] Negative cart total when stacking SAVE1000"
    assert pr_kwargs["head"] == "ghostqa/fix-cart-001"
    assert pr_kwargs["base"] == "main"
    assert "1. Add item worth 500 to cart" in pr_kwargs["body"]
    assert "-const total = subtotal - discount;" in pr_kwargs["body"]
    assert "+const total = Math.max(0, subtotal - discount);" in pr_kwargs["body"]
    assert "Verified by GhostQA Browser Agent" in pr_kwargs["body"]


def test_create_auto_pr_adds_unique_suffix_when_branch_exists() -> None:
    mock_repo = MagicMock()
    mock_repo.get_pulls.return_value = []
    mock_repo.get_contents.return_value = _make_content_file("old\n")

    main_ref = MagicMock()
    main_ref.object.sha = "main-sha-999"
    mock_repo.get_git_ref.return_value = main_ref
    mock_repo.get_labels.return_value = []

    mock_pr = MagicMock()
    mock_pr.html_url = "https://github.com/owner/repo/pull/43"
    mock_repo.create_pull.return_value = mock_pr

    mock_repo.create_git_ref.side_effect = [
        GithubException(422, {"message": "Reference already exists"}, None),
        None,
    ]

    mock_client = MagicMock()
    mock_client.get_repo.return_value = mock_repo

    with patch("bridge.github_pr.Github", return_value=mock_client):
        pr_url = create_auto_pr(
            repo_name="owner/repo",
            file_path="src/controllers/cartController.js",
            fixed_code="new\n",
            bug_report=_sample_bug_report(),
        )

    assert pr_url == "https://github.com/owner/repo/pull/43"
    assert mock_repo.create_git_ref.call_count == 2
    second_ref = mock_repo.create_git_ref.call_args_list[1].kwargs["ref"]
    assert second_ref.startswith("refs/heads/ghostqa/fix-cart-001-")


def test_create_auto_pr_returns_existing_pr_for_duplicate_bug() -> None:
    existing_pr = MagicMock()
    existing_pr.head.ref = "ghostqa/fix-cart-001"
    existing_pr.html_url = "https://github.com/owner/repo/pull/10"

    mock_repo = MagicMock()
    mock_repo.get_pulls.return_value = [existing_pr]

    mock_client = MagicMock()
    mock_client.get_repo.return_value = mock_repo

    with patch("bridge.github_pr.Github", return_value=mock_client):
        pr_url = create_auto_pr(
            repo_name="owner/repo",
            file_path="src/controllers/cartController.js",
            fixed_code="new\n",
            bug_report=_sample_bug_report(),
        )

    assert pr_url == "https://github.com/owner/repo/pull/10"
    mock_repo.create_git_ref.assert_not_called()
    mock_repo.create_pull.assert_not_called()


def test_missing_file_raises_file_not_found_in_repo() -> None:
    mock_repo = MagicMock()
    mock_repo.get_pulls.return_value = []
    mock_repo.get_contents.side_effect = GithubException(
        404, {"message": "Not Found"}, None
    )

    mock_client = MagicMock()
    mock_client.get_repo.return_value = mock_repo

    with patch("bridge.github_pr.Github", return_value=mock_client):
        with pytest.raises(FileNotFoundInRepo):
            get_file_content("owner/repo", "missing/file.js")

        with pytest.raises(FileNotFoundInRepo):
            create_auto_pr(
                repo_name="owner/repo",
                file_path="missing/file.js",
                fixed_code="new\n",
                bug_report=_sample_bug_report(),
            )


def test_missing_token_raises_token_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)

    with pytest.raises(TokenError):
        get_file_content("owner/repo", "src/controllers/cartController.js")

    with pytest.raises(TokenError):
        create_auto_pr(
            repo_name="owner/repo",
            file_path="src/controllers/cartController.js",
            fixed_code="new\n",
            bug_report=_sample_bug_report(),
        )
