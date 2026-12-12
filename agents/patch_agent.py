"""Patch agent that uses a coding LLM to produce a complete fixed source file."""

from __future__ import annotations

from typing import Any, Callable

from agents import call_llm, strip_code_fences
from agents.prompts import PATCH_AGENT_SYSTEM_PROMPT, build_patch_prompt

LLMCallback = Callable[[str, str], str]


def generate_patch(
    broken_file_text: str,
    bug_report: dict[str, Any],
    llm_fn: LLMCallback | None = None,
) -> str:
    """Return the complete fixed file contents for ``broken_file_text``."""
    if not broken_file_text or not broken_file_text.strip():
        raise ValueError("broken_file_text must be non-empty.")

    user_prompt = build_patch_prompt(
        broken_file_text=broken_file_text,
        bug_report=bug_report,
    )

    if llm_fn is not None:
        raw_response = llm_fn(PATCH_AGENT_SYSTEM_PROMPT, user_prompt)
    else:
        raw_response = call_llm(
            system_prompt=PATCH_AGENT_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=0.0,
        )

    fixed_code = strip_code_fences(raw_response)
    if not fixed_code.strip():
        raise RuntimeError("Patch agent returned an empty file.")

    # Preserve trailing newline convention of the original file.
    if broken_file_text.endswith("\n") and not fixed_code.endswith("\n"):
        fixed_code += "\n"

    return fixed_code
