from __future__ import annotations

import json
import os
import re
import warnings
from typing import Any

warnings.filterwarnings(
    "ignore",
    message=r"<built-in function any> is not a Python type.*",
    category=UserWarning,
    module=r"pydantic\._internal\._generate_schema",
)

from google import genai
from google.genai import types

from services.firebase_service import load_environment


DEFAULT_MODEL_NAME = "gemini-3.1-flash-lite-preview"
_client: genai.Client | None = None


def get_model_name() -> str:
    load_environment()
    return os.getenv("GEMINI_MODEL", DEFAULT_MODEL_NAME)


def get_gemini_client() -> genai.Client:
    global _client
    if _client is None:
        load_environment()
        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _client


def _response_text(response: Any) -> str:
    text = getattr(response, "text", None)
    if text:
        return str(text).strip()
    candidates = getattr(response, "candidates", None) or []
    parts: list[str] = []
    for candidate in candidates:
        content = getattr(candidate, "content", None)
        for part in getattr(content, "parts", []) or []:
            part_text = getattr(part, "text", None)
            if part_text:
                parts.append(str(part_text))
    return "\n".join(parts).strip()


def ping_gemini() -> bool:
    try:
        text = generate_text("Reply with exactly: ok")
        return "ok" in text.lower()
    except Exception:
        return False


def generate_text(prompt: str, system_instruction: str | None = None) -> str:
    client = get_gemini_client()
    model_name = get_model_name()
    config = None
    if system_instruction:
        config = types.GenerateContentConfig(system_instruction=system_instruction)
    try:
        response = client.models.generate_content(model=model_name, contents=prompt, config=config)
    except Exception as exc:
        raise RuntimeError(
            f"Gemini model '{model_name}' is unavailable or not enabled. Check GEMINI_MODEL in .env "
            "and verify model access in AI Studio / API project settings."
        ) from exc
    text = _response_text(response)
    if not text:
        raise RuntimeError(f"Gemini model '{model_name}' returned an empty response.")
    return text


def ask_gemini(user_prompt: str, system_prompt: str) -> str:
    return generate_text(user_prompt, system_instruction=system_prompt)


def _extract_json_object(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?", "", stripped, flags=re.IGNORECASE).strip()
        stripped = re.sub(r"```$", "", stripped).strip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("No JSON object found in Gemini response.")
    return stripped[start : end + 1]


def generate_json(prompt: str, system_instruction: str | None = None) -> dict[str, Any]:
    json_prompt = f"{prompt}\n\nReturn JSON only. Do not include markdown fences or commentary."
    text = generate_text(json_prompt, system_instruction=system_instruction)
    return json.loads(_extract_json_object(text))
