"""The AI diagnosis returned by the LLM, validated with Pydantic.

The LLM is asked for exactly this JSON shape. Validation is a little forgiving
(e.g. "92%" -> 92, a single command string -> [command]) because LLMs are.
"""

import re
from typing import Any

from pydantic import BaseModel, Field, field_validator


class Issue(BaseModel):
    """One problem found in the cluster, with its root cause and fix."""

    affected_resource: str = Field(description='e.g. "Deployment/payment-service"')
    root_cause: str
    explanation: str
    fix: str
    kubectl_commands: list[str] = []
    prevention: str = ""
    confidence: int = Field(ge=0, le=100)
    confidence_reasons: list[str] = []

    @field_validator("confidence", mode="before")
    @classmethod
    def parse_percent(cls, value: Any) -> Any:
        # Accept "92%", "92", 0.92 as well as 92
        if isinstance(value, str):
            match = re.search(r"\d+(\.\d+)?", value)
            value = float(match.group()) if match else value
        if isinstance(value, float) and 0 < value <= 1:
            value = value * 100
        if isinstance(value, float):
            value = round(value)
        return value

    @field_validator("kubectl_commands", "confidence_reasons", mode="before")
    @classmethod
    def string_to_list(cls, value: Any) -> Any:
        if isinstance(value, str):
            return [line.strip() for line in value.splitlines() if line.strip()]
        return value


class Diagnosis(BaseModel):
    summary: str
    # Ordered by severity: the most important problem first
    issues: list[Issue] = []
    overall_confidence: int = Field(default=0, ge=0, le=100)
