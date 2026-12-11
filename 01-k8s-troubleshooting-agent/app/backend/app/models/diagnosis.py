"""The AI diagnosis returned by the LLM, validated with Pydantic.

The LLM is asked for exactly this JSON shape. Validation is forgiving, because
free models are not always precise:
- extra fields are ignored
- confidence "85", "85%", 85.0 -> 85; a 0-1 value like 0.85 -> 85; clamped to 0-100
- kubectl_commands / confidence_reasons: a single string becomes a list
- null for an optional text field becomes ""
- a summary longer than 600 characters is cut to 600
"""

import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_SUMMARY_CHARS = 600


def _to_confidence(value: Any) -> Any:
    """'85' / '85%' / 85.0 / 0.85 -> 85, clamped to 0-100. Leaves junk for Pydantic to reject."""
    if isinstance(value, str):
        match = re.search(r"-?\d+(\.\d+)?", value)
        if not match:
            return value
        value = float(match.group())
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return value
    if isinstance(value, float) and 0 < value <= 1:
        value = value * 100  # 0-1 scale
    return max(0, min(100, round(value)))


def _to_str_list(value: Any) -> Any:
    if value is None:
        return []
    if isinstance(value, str):
        return [line.strip() for line in value.splitlines() if line.strip()]
    if isinstance(value, list):
        return [item if isinstance(item, str) else str(item) for item in value if item is not None]
    return value


class Issue(BaseModel):
    """One problem found in the cluster, with its root cause and fix."""

    model_config = ConfigDict(extra="ignore")

    affected_resource: str = Field(default="", description='e.g. "Deployment/payment-service"')
    root_cause: str
    explanation: str = ""
    fix: str
    kubectl_commands: list[str] = []
    prevention: str = ""
    confidence: int = Field(default=50, ge=0, le=100)
    confidence_reasons: list[str] = []

    @field_validator("confidence", mode="before")
    @classmethod
    def parse_confidence(cls, value: Any) -> Any:
        return 50 if value is None else _to_confidence(value)

    @field_validator("kubectl_commands", "confidence_reasons", mode="before")
    @classmethod
    def string_to_list(cls, value: Any) -> Any:
        return _to_str_list(value)

    @field_validator("affected_resource", "explanation", "prevention", mode="before")
    @classmethod
    def none_to_empty(cls, value: Any) -> Any:
        return "" if value is None else value


class Diagnosis(BaseModel):
    model_config = ConfigDict(extra="ignore")

    summary: str
    # Ordered by severity: the most important problem first
    issues: list[Issue] = []
    overall_confidence: int = Field(default=0, ge=0, le=100)

    @field_validator("summary", mode="after")
    @classmethod
    def cut_summary(cls, value: str) -> str:
        return value if len(value) <= MAX_SUMMARY_CHARS else value[: MAX_SUMMARY_CHARS - 3] + "..."

    @field_validator("overall_confidence", mode="before")
    @classmethod
    def parse_confidence(cls, value: Any) -> Any:
        return 0 if value is None else _to_confidence(value)

    @field_validator("issues", mode="before")
    @classmethod
    def none_to_list(cls, value: Any) -> Any:
        return [] if value is None else value
