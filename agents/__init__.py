"""GhostQA AI Agent pipeline package."""

from __future__ import annotations

import json
import os
import re
from typing import Any

import requests

DEFAULT_GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
DEFAULT_OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")


def strip_code_fences(text: str) -> str:
    """Remove leading and trailing markdown code fences from an LLM response."""
    cleaned = text.strip()
    fence_match = re.match(
        r"^```[a-zA-Z0-9_-]*\s*\n(.*?)\n```\s*$",
        cleaned,
        flags=re.DOTALL,
    )
    if fence_match:
        return fence_match.group(1).strip("\n")
    return cleaned


def extract_json(text: str) -> dict[str, Any]:
    """Parse a JSON object from raw or markdown-fenced LLM output."""
    cleaned = strip_code_fences(text)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if match:
        parsed = json.loads(match.group(0))
        if isinstance(parsed, dict):
            return parsed

    raise ValueError(f"Could not extract a JSON object from LLM response: {text[:200]}")


def call_llm(
    system_prompt: str,
    user_prompt: str,
    image_base64: str | None = None,
    temperature: float = 0.1,
    timeout: int = 45,
) -> str:
    """Invoke the configured LLM (Gemini or OpenAI) and return its text response."""
    provider = os.getenv("LLM_PROVIDER", "").strip().lower()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()

    if not provider:
        if gemini_key:
            provider = "gemini"
        elif openai_key:
            provider = "openai"
        else:
            raise RuntimeError(
                "No LLM API key configured. Set GEMINI_API_KEY or OPENAI_API_KEY."
            )

    if provider == "gemini":
        if not gemini_key:
            raise RuntimeError("LLM_PROVIDER=gemini but GEMINI_API_KEY is not set.")
        return _call_gemini(
            api_key=gemini_key,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            image_base64=image_base64,
            temperature=temperature,
            timeout=timeout,
        )

    if provider == "openai":
        if not openai_key:
            raise RuntimeError("LLM_PROVIDER=openai but OPENAI_API_KEY is not set.")
        return _call_openai(
            api_key=openai_key,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            image_base64=image_base64,
            temperature=temperature,
            timeout=timeout,
        )

    raise ValueError(f"Unsupported LLM_PROVIDER: {provider!r}")


def _call_gemini(
    api_key: str,
    system_prompt: str,
    user_prompt: str,
    image_base64: str | None,
    temperature: float,
    timeout: int,
) -> str:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{DEFAULT_GEMINI_MODEL}:generateContent?key={api_key}"
    )
    parts: list[dict[str, Any]] = [{"text": user_prompt}]
    if image_base64:
        parts.append(
            {
                "inline_data": {
                    "mime_type": "image/png",
                    "data": image_base64,
                }
            }
        )

    payload: dict[str, Any] = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"temperature": temperature},
    }
    resp = requests.post(url, json=payload, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()
    candidates = data.get("candidates") or []
    if not candidates:
        raise RuntimeError(f"Gemini returned no candidates: {data}")
    content_parts = candidates[0].get("content", {}).get("parts", [])
    return "".join(part.get("text", "") for part in content_parts).strip()


def _call_openai(
    api_key: str,
    system_prompt: str,
    user_prompt: str,
    image_base64: str | None,
    temperature: float,
    timeout: int,
) -> str:
    url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1") + "/chat/completions"
    user_content: Any
    if image_base64:
        user_content = [
            {"type": "text", "text": user_prompt},
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/png;base64,{image_base64}"},
            },
        ]
    else:
        user_content = user_prompt

    payload = {
        "model": DEFAULT_OPENAI_MODEL,
        "temperature": temperature,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError(f"OpenAI returned no choices: {data}")
    return (choices[0].get("message", {}).get("content") or "").strip()
