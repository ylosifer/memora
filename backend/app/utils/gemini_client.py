"""Shared Gemini Interactions API helper with fast-fail retries and model cooldown."""

import logging
import time
from typing import Any, Dict, List, Optional

from app.config import get_settings

logger = logging.getLogger(__name__)

FALLBACK_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
]

# Skip temporarily unavailable models (e.g. HTTP 503) for a brief cooldown window
_MODEL_COOLDOWN_UNTIL: Dict[str, float] = {}
COOLDOWN_SECONDS = 180.0


def call_gemini_interaction(
    prompt: str,
    response_format: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Execute a Gemini Interactions API call using the configured model,
    failing fast on 503/timeouts so fallback models and deterministic fallback respond quickly.
    """
    from google import genai
    from google.genai import types

    settings = get_settings()
    client = genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(
            timeout=12000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )

    candidates: List[str] = [settings.gemini_model]
    for model_name in FALLBACK_MODELS:
        if model_name not in candidates:
            candidates.append(model_name)

    now = time.monotonic()
    active_candidates = [m for m in candidates if _MODEL_COOLDOWN_UNTIL.get(m, 0.0) <= now]
    if not active_candidates:
        raise RuntimeError("All Gemini models are in temporary cooldown; falling back to deterministic engine.")

    last_exc: Optional[Exception] = None
    for model_name in active_candidates:
        try:
            kwargs: Dict[str, Any] = {
                "model": model_name,
                "input": prompt,
            }
            if response_format is not None:
                kwargs["response_format"] = response_format

            interaction = client.interactions.create(**kwargs)
            if interaction.output_text:
                return interaction.output_text.strip()
        except Exception as exc:
            last_exc = exc
            _MODEL_COOLDOWN_UNTIL[model_name] = time.monotonic() + COOLDOWN_SECONDS
            logger.warning("Gemini model '%s' failed (%s); cooling down and trying fallback.", model_name, exc)

    if last_exc:
        raise last_exc
    raise RuntimeError("Gemini returned empty output.")
