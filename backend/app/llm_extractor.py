from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Optional

import httpx
from pydantic import ValidationError

from .models import RawProposedItem

SYSTEM_PROMPT = """You are a strict requirements extractor for BriefReady, a tool that audits vague freelance client messages.
Your job is ONLY to extract atomic claims that are explicitly present in the client's message and map each to one of 7 fixed slots.
You MUST NEVER invent missing details, guess page counts, write the brief, or rewrite quotes.

The 7 allowed slot values (use exact strings):
1. "project_goal" — clear output / project type (e.g. "website for my cake shop", "30-second promo video") or vague goal ("something digital")
2. "deliverables_scope" — concrete count or list (e.g. "5-page", "3 logo concepts", "4 screens") or vague scope ("a full package")
3. "features_specs" — specific functions/formats ("online ordering", "contact form", "SVG + PNG", "1080p") OR subjective style/UX words ("modern", "simple", "clean", "user-friendly")
4. "dates_deadlines" — concrete date/duration ("by 20 January", "in 2 weeks", "next Friday") OR vague timing ("quickly", "ASAP", "jaldi")
5. "responsibilities" — who provides text, images, logo, brand assets, or hosting ("I will send my logo")
6. "constraints_budget" — budget figure, platform, brand rule, or vague budget ("₹25,000", "Shopify", "affordable", "sasta")
7. "definition_of_done" — acceptance criteria, number of revisions, handover format ("2 rounds of revisions", "final files in Figma")

CRITICAL RULES:
- Return ONLY valid JSON matching: {"items": [{"slot": "...", "status": "confirmed"|"unclear", "summary": "...", "quote": "..."}]}
- ONE short atomic quote per claim! For example, from "a modern 5-page website for my cake shop", emit SEPARATE items:
  * project_goal / confirmed / quote: "website for my cake shop"
  * deliverables_scope / confirmed / quote: "5-page"
  * features_specs / unclear / quote: "modern"
- Every "quote" MUST be copied verbatim character-for-character from the client's message.
- If the input is a multi-message thread or includes a client follow-up reply with conflicting/updated scope counts, deadlines, budgets, features, responsibilities, or revisions (e.g. "1-page" earlier and "5 pages" later, or "₹15,000" and "₹28,000"), emit BOTH claims separately with their exact quotes — NEVER merge or silently drop earlier claims, so backend conflict rules can compare them.
- Do NOT emit "missing" items — backend code detects missing slots automatically.
- Understand informal WhatsApp chat and mixed Hindi-English (Hinglish) naturally (e.g. "jaldi", "sasta", "tagda", "bindaas", "adjust kar lenge", "dekh lenge", "bhej dunga").
"""


@dataclass(frozen=True)
class ExtractionResult:
    proposals: list[RawProposedItem]
    provider: Optional[str]
    error: Optional[str] = None


def _parse_llm_json(raw_text: str) -> list[RawProposedItem]:
    """Extract JSON payload safely even if wrapped in markdown fences or extra prose."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        obj_match = re.search(r"\{[\s\S]*\}", cleaned)
        if not obj_match:
            return []
        data = json.loads(obj_match.group(0))

    raw_items = data.get("items", []) if isinstance(data, dict) else data
    if not isinstance(raw_items, list):
        return []

    parsed: list[RawProposedItem] = []
    for entry in raw_items:
        if not isinstance(entry, dict):
            continue
        try:
            parsed.append(RawProposedItem.model_validate(entry))
        except ValidationError:
            # Strict Pydantic validation drops malformed slots/statuses
            continue
    return parsed


def _detect_provider() -> Optional[tuple[str, str, str]]:
    """Return `(provider_name, api_key, model)` if an LLM key is configured on the backend."""
    preferred = os.getenv("LLM_PROVIDER", "auto").strip().lower()

    candidates: list[tuple[str, str, str]] = [
        ("gemini", os.getenv("GEMINI_API_KEY", "").strip(), os.getenv("GEMINI_MODEL", "gemini-4-hydrogen").strip()),
        ("openai", os.getenv("OPENAI_API_KEY", "").strip(), os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()),
        ("groq", os.getenv("GROQ_API_KEY", "").strip(), os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()),
        ("openrouter", os.getenv("OPENROUTER_API_KEY", "").strip(), os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash").strip()),
    ]

    if preferred != "auto":
        for name, key, model in candidates:
            if name == preferred and key:
                return (name, key, model)
        return None

    for name, key, model in candidates:
        if key:
            return (name, key, model)
    return None


def get_configured_provider_name() -> Optional[str]:
    detected = _detect_provider()
    return f"{detected[0]}:{detected[2]}" if detected else None


def _extract_gemini_text(data: dict) -> str:
    """Extract text content from either Gemini Interactions API or generateContent responses."""
    outputs = data.get("outputs")
    if isinstance(outputs, list):
        texts = [
            o["text"]
            for o in outputs
            if isinstance(o, dict) and isinstance(o.get("text"), str) and o.get("type", "text") == "text"
        ]
        if texts:
            return "\n".join(texts)
    candidates = data.get("candidates")
    if isinstance(candidates, list) and candidates:
        parts = candidates[0].get("content", {}).get("parts", [])
        if parts and isinstance(parts[0], dict) and isinstance(parts[0].get("text"), str):
            return parts[0]["text"]
    raise KeyError("No text output in Gemini response")


async def _call_gemini(api_key: str, model: str, message: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9._-]+", model):
        raise ValueError("Invalid Gemini model identifier")
    headers = {
        "x-goog-api-key": api_key,
        "Content-Type": "application/json",
    }
    prompt_input = f"{SYSTEM_PROMPT}\n\nReturn ONLY raw JSON.\n\nClient message:\n{message}"
    fallback_models = list(dict.fromkeys([model, "gemini-4-hydrogen", "gemini-2.5-flash"]))
    last_exc: Exception | None = None

    async with httpx.AsyncClient(timeout=25.0) as client:
        # 1. Gemini Interactions API (supported by Google AI Studio AQ. and AIza keys)
        for candidate_model in fallback_models:
            try:
                resp = await client.post(
                    "https://generativelanguage.googleapis.com/v1beta/interactions",
                    headers=headers,
                    json={"model": candidate_model, "input": prompt_input},
                )
                resp.raise_for_status()
                return _extract_gemini_text(resp.json())
            except httpx.HTTPStatusError as exc:
                last_exc = exc
                if exc.response is not None and exc.response.status_code in (400, 404, 429, 503):
                    continue
                raise

        # 2. Classic generateContent fallback for legacy AIza keys / models
        legacy_payload = {
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": f"Client message:\n{message}"}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }
        for candidate_model in fallback_models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{candidate_model}:generateContent"
            try:
                resp = await client.post(url, headers=headers, json=legacy_payload)
                resp.raise_for_status()
                return _extract_gemini_text(resp.json())
            except httpx.HTTPStatusError as exc:
                last_exc = exc
                if exc.response is not None and exc.response.status_code in (400, 404, 429, 503):
                    continue
                raise

    if last_exc is not None:
        raise last_exc
    raise RuntimeError("No Gemini model candidates available")


async def _call_openai_compatible(base_url: str, api_key: str, model: str, message: str) -> str:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Client message:\n{message}"},
        ],
    }
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(f"{base_url}/chat/completions", headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]


async def extract_with_llm(message: str) -> ExtractionResult:
    """Call the configured backend LLM provider (API key stays strictly server-side)."""
    detected = _detect_provider()
    if not detected:
        return ExtractionResult(proposals=[], provider=None, error="No LLM API key configured.")

    provider, api_key, model = detected
    label = f"{provider} ({model})"
    try:
        if provider == "gemini":
            raw = await _call_gemini(api_key, model, message)
        elif provider == "openai":
            raw = await _call_openai_compatible("https://api.openai.com/v1", api_key, model, message)
        elif provider == "groq":
            raw = await _call_openai_compatible("https://api.groq.com/openai/v1", api_key, model, message)
        elif provider == "openrouter":
            raw = await _call_openai_compatible("https://openrouter.ai/api/v1", api_key, model, message)
        else:
            return ExtractionResult(proposals=[], provider=None, error=f"Unsupported provider: {provider}")

        proposals = _parse_llm_json(raw)
        return ExtractionResult(proposals=proposals, provider=label, error=None)
    except httpx.HTTPStatusError as exc:  # pragma: no cover - upstream HTTP error fallback
        code = exc.response.status_code if exc.response is not None else "unknown"
        return ExtractionResult(
            proposals=[],
            provider=label,
            error=f"AI service unavailable (HTTP {code}); switched to Limited Offline Mode.",
        )
    except Exception as exc:  # pragma: no cover - network failure fallback
        return ExtractionResult(
            proposals=[],
            provider=label,
            error=f"AI service unavailable ({type(exc).__name__}); switched to Limited Offline Mode.",
        )
