"""LLM Client: calls OpenRouter's chat completions API with HTTPX.

OPENROUTER_MODEL is a comma-separated list of models. We try them in order:
- HTTP 429 (rate limit)                                -> wait 5s, retry the same model once,
                                                          then try the next model
- HTTP 5xx, timeout or network error                   -> try the next model
- the model answered but not with valid JSON          -> try the next model
- HTTP 401/403 (bad key)                               -> stop, no point retrying

The API key is only ever put in the Authorization header. It is never logged.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, TypeVar

import httpx
from loguru import logger

from app.core.config import get_settings

T = TypeVar("T")

PER_MODEL_TIMEOUT_SECONDS = 90.0  # default; OPENROUTER_TIMEOUT_SECONDS overrides it
MAX_TOKENS = 4000  # >= 2000 so the JSON is not cut off; room for reasoning models
RETRY_429_WAIT_SECONDS = 5.0
LOGGED_REPLY_CHARS = 300  # how much of an unusable reply we log


class LLMError(Exception):
    """The LLM could not give us a usable answer. The message is safe to show to users."""


@dataclass
class LLMResult:
    value: Any  # whatever `parse` returned
    model: str


def _post(client: httpx.Client, model: str, messages: list[dict[str, str]], deadline: float) -> httpx.Response:
    """POST the chat request, giving up once `deadline` (time.monotonic()) has passed.

    httpx's read timeout only limits the gap BETWEEN chunks, and OpenRouter sends
    keep-alive bytes while a model thinks, so we enforce a total time limit ourselves.
    """
    body = {
        "model": model,
        "messages": messages,
        "temperature": 0,  # deterministic as possible
        "max_tokens": MAX_TOKENS,
        # Ask for a bare JSON object (providers that support it enforce valid JSON)
        "response_format": {"type": "json_object"},
    }
    with client.stream("POST", "/chat/completions", json=body) as response:
        chunks = []
        for chunk in response.iter_bytes():
            chunks.append(chunk)
            if time.monotonic() > deadline:
                raise httpx.ReadTimeout("model took too long")
        return httpx.Response(response.status_code, content=b"".join(chunks), request=response.request)


def _error_message(response: httpx.Response) -> str:
    """OpenRouter's error message only (the raw body also holds account ids)."""
    try:
        return str(response.json()["error"]["message"])[:200]
    except (ValueError, KeyError, TypeError):
        return response.reason_phrase


def _reply_text(data: dict[str, Any]) -> tuple[str, str]:
    """(text, field) of the first choice.

    Normally the answer is in "content". Some reasoning models leave "content"
    empty and put everything, JSON included, in "reasoning", so look there too.
    """
    try:
        message = data["choices"][0]["message"]
    except (KeyError, IndexError, TypeError):
        return "", "content"
    if not isinstance(message, dict):
        return "", "content"
    if message.get("content"):
        return str(message["content"]), "content"
    if message.get("reasoning"):
        return str(message["reasoning"]), "reasoning"
    return "", "content"


def _send(client: httpx.Client, model: str, messages: list[dict[str, str]], timeout_seconds: float) -> httpx.Response:
    """One model: POST, and on HTTP 429 wait a little and retry ONCE."""
    response = _post(client, model, messages, time.monotonic() + timeout_seconds)
    if response.status_code == 429:
        logger.warning(
            "LLM model {} rate limited (HTTP 429), retrying once in {:.0f}s", model, RETRY_429_WAIT_SECONDS
        )
        time.sleep(RETRY_429_WAIT_SECONDS)
        response = _post(client, model, messages, time.monotonic() + timeout_seconds)
    return response


def chat_json(messages: list[dict[str, str]], parse: Callable[[str], T]) -> LLMResult:
    """Send `messages`, parse the reply with `parse`, falling back across models.

    `parse` turns the reply text into a result and raises ValueError if the text
    is unusable (e.g. not valid JSON). Raises LLMError if no model succeeds.
    """
    settings = get_settings()
    api_key = settings.openrouter_api_key.get_secret_value()
    models = settings.openrouter_model_list
    if not api_key:
        raise LLMError("OPENROUTER_API_KEY is not set, so AI analysis is unavailable")
    if not models:
        raise LLMError("OPENROUTER_MODEL is not set, so AI analysis is unavailable")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "X-Title": "AI Kubernetes Agent",
    }
    timeout_seconds = settings.openrouter_timeout_seconds or PER_MODEL_TIMEOUT_SECONDS
    timeout = httpx.Timeout(timeout_seconds, connect=10.0)
    failures: list[str] = []

    with httpx.Client(base_url=settings.openrouter_base_url, headers=headers, timeout=timeout) as client:
        for model in models:
            started = time.monotonic()
            try:
                response = _send(client, model, messages, timeout_seconds)
            except httpx.TimeoutException:
                logger.warning("LLM model {} timed out after {:.0f}s, trying next model", model, time.monotonic() - started)
                failures.append(f"{model}: timeout")
                continue
            except httpx.HTTPError as exc:
                logger.warning("LLM model {} request failed ({}), trying next model", model, type(exc).__name__)
                failures.append(f"{model}: {type(exc).__name__}")
                continue

            elapsed = time.monotonic() - started
            if response.status_code in (401, 403):
                logger.error("OpenRouter rejected the API key (HTTP {})", response.status_code)
                raise LLMError(f"OpenRouter rejected the API key (HTTP {response.status_code})")
            if response.status_code != 200:
                # 429 / 5xx are the expected ones; 400/404 usually mean this model is unavailable
                detail = _error_message(response)
                logger.warning("LLM model {} returned HTTP {} ({}), trying next model", model, response.status_code, detail)
                failures.append(f"{model}: HTTP {response.status_code}")
                continue

            try:
                data = response.json()
            except ValueError:
                data = {}
            # OpenRouter can return HTTP 200 with an error object from the upstream provider
            if isinstance(data, dict) and data.get("error"):
                logger.warning("LLM model {} returned an error ({}), trying next model", model, _error_message(response))
                failures.append(f"{model}: provider error")
                continue

            text, field = _reply_text(data)
            try:
                value = parse(text)
            except ValueError as exc:
                # Show what the model actually said (the reply never contains our key)
                preview = text[:LOGGED_REPLY_CHARS].replace("\n", " ") or "<empty reply>"
                logger.warning(
                    "LLM model {} gave an unusable answer ({}), trying next model. Reply {} starts with: {}",
                    model, str(exc)[:200], field, preview,
                )
                failures.append(f"{model}: invalid answer")
                continue

            logger.info("LLM answer from model {} in {:.1f}s", model, elapsed)
            return LLMResult(value=value, model=model)

    logger.error("All LLM models failed: {}", "; ".join(failures))
    raise LLMError("No AI model could produce a diagnosis (" + "; ".join(failures) + ")")
