"""Custom exceptions for the GhostQA GitHub Auto-PR Bridge."""


class BridgeError(Exception):
    """Base exception for GitHub Auto-PR Bridge errors."""


class TokenError(BridgeError):
    """Raised when GITHUB_TOKEN is missing, empty, or rejected by GitHub."""


class FileNotFoundInRepo(BridgeError):
    """Raised when the target file path does not exist in the repository."""


class DuplicatePR(BridgeError):
    """Raised when an open PR already exists for the same bug ID."""
