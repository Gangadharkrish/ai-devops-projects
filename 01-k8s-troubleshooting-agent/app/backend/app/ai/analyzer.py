"""Root Cause Analyzer, Fix Recommendation Engine and Confidence Engine.

The LLM does the reasoning (root cause + fix, guided by the prompt). This module
turns its raw reply into a validated Diagnosis:

1. json_objects(): every JSON object in the reply. Reasoning models may add
   <think>...</think> blocks, markdown fences, draft JSON or chatty text around
   the real answer.
2. parse_diagnosis(): keep the LAST object that validates as a Diagnosis and
   passes the quality check (the final answer comes after any drafts).
3. apply_confidence_rules(): simple, explainable sanity checks on the score.
"""

import json
import re
from typing import Any

from pydantic import ValidationError

from app.models.diagnosis import MAX_SUMMARY_CHARS, Diagnosis

THINK_BLOCK = re.compile(r"<think(ing)?>.*?</think(ing)?>", re.IGNORECASE | re.DOTALL)
UNSUPPORTED_CONFIDENCE_CAP = 50  # max confidence for an issue that cites no evidence
MAX_LOGGED_ERRORS = 3  # validation errors reported when nothing matches


def json_objects(text: str) -> list[dict[str, Any]]:
    """Every JSON object in `text`, in the order they start (nested ones included)."""
    text = THINK_BLOCK.sub("", text or "")
    decoder = json.JSONDecoder()
    objects = []
    for match in re.finditer(r"\{", text):
        try:
            obj, _ = decoder.raw_decode(text, match.start())
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            objects.append(obj)
    return objects


def _validation_problem(diagnosis: Diagnosis, expect_issues: bool) -> str | None:
    """Why this diagnosis is unusable even though it has the right shape (None = fine).

    A long summary is not a reason: Diagnosis cuts it to MAX_SUMMARY_CHARS.
    """
    if expect_issues and not diagnosis.issues:
        return "issues is empty but the evidence has failing pods"
    return None


def _format_errors(exc: ValidationError) -> str:
    """First few Pydantic errors as "field: message; field: message"."""
    parts = []
    for err in exc.errors()[:MAX_LOGGED_ERRORS]:
        field = ".".join(str(p) for p in err["loc"]) or "(root)"
        parts.append(f"{field}: {err['msg']}")
    return "; ".join(parts)


def _looks_like_diagnosis(data: dict[str, Any]) -> bool:
    return "summary" in data or "issues" in data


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


def parse_diagnosis(text: str, expect_issues: bool = False) -> Diagnosis:
    """LLM reply text -> validated Diagnosis. Raises ValueError if unusable.

    `expect_issues`: the evidence shows failing pods, so an empty issues list is wrong.
    """
    objects = json_objects(text)
    if not objects:
        raise ValueError("no JSON object found in the model reply")

    problem = None
    validation_errors = None  # errors of the last object that looked like a diagnosis
    for data in reversed(objects):  # last first: the final answer comes after drafts
        try:
            diagnosis = Diagnosis.model_validate(data)
        except ValidationError as exc:
            if validation_errors is None and _looks_like_diagnosis(data):
                validation_errors = _format_errors(exc)
            continue
        reason = _validation_problem(diagnosis, expect_issues)
        if reason is None:
            return apply_confidence_rules(diagnosis)
        problem = problem or reason
    if problem:
        raise ValueError(problem)
    if validation_errors:
        raise ValueError(f"no JSON object matched the diagnosis format ({validation_errors})")
    raise ValueError("no JSON object matched the diagnosis format (no object had summary/issues)")
