"""Vision-Action browser agent using Playwright to discover bugs and capture errors."""

from __future__ import annotations

import base64
from typing import Any, Callable

try:
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import Page, sync_playwright
except ImportError:  # pragma: no cover - allows importing before playwright install
    PlaywrightError = Exception  # type: ignore[assignment,misc]
    Page = Any  # type: ignore[assignment,misc]
    sync_playwright = None  # type: ignore[assignment]

from agents import call_llm, extract_json
from agents.prompts import VISION_AGENT_SYSTEM_PROMPT, build_vision_prompt

VisionCallback = Callable[[str, str], dict[str, Any]]


def _default_vision_decide(user_prompt: str, screenshot_b64: str) -> dict[str, Any]:
    raw = call_llm(
        system_prompt=VISION_AGENT_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        image_base64=screenshot_b64,
    )
    return extract_json(raw)


def _execute_action(page: Page, decision: dict[str, Any]) -> str | None:
    """Execute a single click or type action on the Playwright page."""
    action = str(decision.get("action", "")).strip().lower()
    selector = str(decision.get("selector", "")).strip()
    text = str(decision.get("text", ""))
    reason = str(decision.get("reason", "")).strip()

    if action == "done":
        return None

    if not selector:
        raise ValueError(f"Vision agent returned action={action!r} without a selector.")

    locator = page.locator(selector).first
    locator.wait_for(state="visible", timeout=5000)

    if action == "click":
        locator.click(timeout=5000)
        return reason or f"Click '{selector}'"

    if action == "type":
        locator.fill(text, timeout=5000)
        return reason or f"Type '{text}' into '{selector}'"

    raise ValueError(f"Unsupported vision agent action: {action!r}")


def _build_error_summary(
    console_errors: list[str],
    http_errors: list[dict[str, Any]],
    visual_bug_summary: str,
) -> str:
    """Combine captured runtime and visual errors into a single diagnostic message."""
    parts: list[str] = []
    if http_errors:
        for err in http_errors:
            body = f" - {err['body']}" if err.get("body") else ""
            parts.append(f"HTTP {err['status']} at {err['url']}{body}")
    if console_errors:
        parts.extend(console_errors)
    if visual_bug_summary:
        parts.append(f"Visual check: {visual_bug_summary}")
    return " | ".join(parts)


def run(
    app_url: str,
    max_steps: int = 15,
    headless: bool = True,
    vision_fn: VisionCallback | None = None,
) -> dict[str, Any]:
    """Explore ``app_url`` in a real browser until a bug is found or ``max_steps`` elapse.

    Returns:
        dict with keys: ``bug_found``, ``steps``, ``error_message``,
        ``failing_url``, ``console_errors``, and ``http_errors``.
    """
    if sync_playwright is None:
        raise RuntimeError(
            "playwright is not installed. Run 'pip install playwright && playwright install chromium'."
        )

    decide = vision_fn or _default_vision_decide
    steps: list[str] = []
    console_errors: list[str] = []
    http_errors: list[dict[str, Any]] = []
    failing_url = app_url
    visual_bug_summary = ""
    bug_found = False

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()

        def on_console(msg: Any) -> None:
            if msg.type == "error":
                console_errors.append(msg.text)

        def on_page_error(exc: Exception) -> None:
            console_errors.append(f"Uncaught page error: {exc}")

        def on_response(response: Any) -> None:
            if response.status >= 500:
                body_snippet = ""
                try:
                    body_snippet = response.text()[:400].strip()
                except Exception:
                    pass
                http_errors.append(
                    {
                        "status": response.status,
                        "url": response.url,
                        "body": body_snippet,
                    }
                )

        page.on("console", on_console)
        page.on("pageerror", on_page_error)
        page.on("response", on_response)

        try:
            page.goto(app_url, wait_until="networkidle", timeout=15000)
            steps.append(f"Open {app_url}")

            for _ in range(max_steps):
                if http_errors or console_errors:
                    bug_found = True
                    failing_url = (
                        http_errors[-1]["url"] if http_errors else page.url
                    )
                    break

                screenshot_bytes = page.screenshot(full_page=True)
                screenshot_b64 = base64.b64encode(screenshot_bytes).decode("ascii")
                prompt = build_vision_prompt(
                    current_url=page.url,
                    steps=steps,
                    console_errors=console_errors,
                    http_errors=http_errors,
                )

                decision = decide(prompt, screenshot_b64)
                if decision.get("bug_found"):
                    bug_found = True
                    visual_bug_summary = str(decision.get("bug_summary", "")).strip()
                    if decision.get("reason"):
                        steps.append(str(decision["reason"]).strip())
                    failing_url = page.url
                    break

                if str(decision.get("action", "")).strip().lower() == "done":
                    break

                try:
                    recorded = _execute_action(page, decision)
                    if recorded:
                        steps.append(recorded)
                    page.wait_for_timeout(500)
                except PlaywrightError as exc:
                    console_errors.append(f"Action error: {exc}")
                    steps.append(
                        f"Attempted {decision.get('action')} on "
                        f"{decision.get('selector')} (failed)"
                    )

                if http_errors or console_errors:
                    bug_found = True
                    failing_url = (
                        http_errors[-1]["url"] if http_errors else page.url
                    )
                    break
        finally:
            context.close()
            browser.close()

    error_message = _build_error_summary(
        console_errors=console_errors,
        http_errors=http_errors,
        visual_bug_summary=visual_bug_summary,
    )
    if not error_message and bug_found:
        error_message = "Visual or functional bug detected by browser agent."

    return {
        "bug_found": bug_found,
        "steps": steps,
        "error_message": error_message,
        "failing_url": failing_url,
        "console_errors": console_errors,
        "http_errors": http_errors,
    }
