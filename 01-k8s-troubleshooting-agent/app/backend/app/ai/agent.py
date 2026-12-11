"""AI Kubernetes Agent: investigation payload -> diagnosis.

    Prompt Builder -> LLM Client -> Root Cause Analyzer / Fix / Confidence
    (prompt_builder)  (llm_client)   (analyzer)
"""

from dataclasses import dataclass
from functools import partial
from typing import Any

from loguru import logger

from app.ai.analyzer import parse_diagnosis
from app.ai.llm_client import LLMError, chat_json
from app.ai.prompt_builder import build_messages
from app.models.diagnosis import Diagnosis


@dataclass
class AgentResult:
    diagnosis: Diagnosis | None = None
    model_used: str | None = None
    error: str | None = None  # set when no diagnosis could be produced


def build_prompt(investigation_data: dict[str, Any]) -> list[dict[str, str]]:
    return build_messages(investigation_data)


def has_failing_pods(investigation_data: dict[str, Any]) -> bool:
    return bool((investigation_data.get("pods") or {}).get("problematic_pods"))


def analyze(investigation_data: dict[str, Any]) -> AgentResult:
    """Ask the LLM to diagnose the evidence. Never raises: errors go in `error`."""
    messages = build_prompt(investigation_data)
    try:
        # With failing pods, a diagnosis with no issues is wrong: try the next model
        parse = partial(parse_diagnosis, expect_issues=has_failing_pods(investigation_data))
        result = chat_json(messages, parse)
    except LLMError as exc:
        return AgentResult(error=str(exc))
    except Exception:  # noqa: BLE001 - a bug here must not crash /investigate
        logger.exception("Unexpected error during AI analysis")
        return AgentResult(error="Unexpected error during AI analysis")

    diagnosis: Diagnosis = result.value
    logger.info("Diagnosis: {} issue(s), overall confidence {}%", len(diagnosis.issues), diagnosis.overall_confidence)
    return AgentResult(diagnosis=diagnosis, model_used=result.model)
