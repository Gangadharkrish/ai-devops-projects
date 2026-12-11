"""Root Cause Analyzer, Fix Recommendation Engine and Confidence Engine.

The LLM does the reasoning (root cause + fix, guided by the prompt). This module
turns its raw reply into a validated Diagnosis:

1. extract_json(): pull the JSON object out of the reply. Reasoning models may add
   <think>...</think> blocks, markdown fences or chatty text around it.
2. parse_diagnosis(): validate it with Pydantic (root cause, fix, commands, ...).
3. apply_confidence_rules(): simple, explainable sanity checks on the score.
"""

import json
import re
from typing import Any

from pydantic import ValidationError

from app.models.diagnosis import Diagnosis

THINK_BLOCK = re.compile(r"<think(ing)?>.*?</think(ing)?>", re.IGNORECASE | re.DOTALL)
UNSUPPORTED_CONFIDENCE_CAP = 50  # max confidence for an issue that cites no evidence


def extract_json(text: str) -> dict[str, Any]:
    """Find the first JSON object in `text` that looks like a diagnosis."""
    text = THINK_BLOCK.sub("", text or "")
    decoder = json.JSONDecoder()
    candidates: list[dict[str, Any]] = []
    for match in re.finditer(r"\{", text):
        try:
            obj, _ = decoder.raw_decode(text, match.start())
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            if "summary" in obj or "issues" in obj:
                return obj
            candidates.append(obj)
    if candidates:
        return candidates[0]
    raise ValueError("no JSON object found in the model reply")


def apply_confidence_rules(diagnosis: Diagnosis) -> Diagnosis:
    """Confidence Engine: keep the scores honest.

    - An issue with no supporting evidence is capped at 50%.
    - Overall confidence = the lowest issue confidence (we are only as sure as our
      least certain finding). With no issues, keep what the model said.
    """
    for issue in diagnosis.issues:
        if not issue.confidence_reasons:
            issue.confidence = min(issue.confidence, UNSUPPORTED_CONFIDENCE_CAP)
    if diagnosis.issues:
        diagnosis.overall_confidence = min(issue.confidence for issue in diagnosis.issues)
    return diagnosis


def parse_diagnosis(text: str) -> Diagnosis:
    """LLM reply text -> validated Diagnosis. Raises ValueError if unusable."""
    data = extract_json(text)
    try:
        diagnosis = Diagnosis.model_validate(data)
    except ValidationError as exc:
        # Short, readable reason: which fields were wrong
        fields = ", ".join(".".join(str(p) for p in err["loc"]) for err in exc.errors()[:5])
        raise ValueError(f"reply did not match the diagnosis format ({fields})") from exc
    return apply_confidence_rules(diagnosis)
