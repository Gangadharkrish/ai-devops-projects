"""Prompt Builder: turns the investigation payload into a small, structured LLM prompt.

Two jobs:
1. compact_evidence(): keep only the facts an SRE needs, truncated, so the
   prompt fits a free model's context window.
2. build_messages(): a fixed system prompt (Senior Kubernetes SRE + strict JSON
   output format) and a user message with the evidence.
"""

import json
from typing import Any

MAX_TEXT = 300  # characters kept from any single message / log line
MAX_LOG_LINES = 10  # log lines kept per container
MAX_ITEMS = 15  # pods, events, deployments, services kept per section
MAX_EVIDENCE_CHARS = 12_000  # hard cap on the evidence JSON

SYSTEM_PROMPT = """You are a Senior Kubernetes SRE investigating a production incident.

You receive evidence collected with read-only kubectl commands: pod status, logs,
warning events, deployment health and networking findings.

Rules:
- Correlate the evidence (pod state + logs + events + deployment + service) to find
  the ROOT CAUSE. Do not just repeat log lines.
- Report one issue per distinct problem. Order issues by severity (most severe first).
  Healthy resources are not issues.
- Only use facts from the evidence. If the evidence is not enough, say what is missing
  and lower the confidence.
- Fixes must be concrete, Kubernetes-specific and beginner friendly. Name the exact
  resource, field and value to change. No generic advice like "check your configuration".
- kubectl_commands: real commands with the real namespace and resource names from the
  evidence (e.g. kubectl -n demo set env deployment/payment-service DATABASE_URL=...).
  Use placeholders like <value> only for values the evidence does not contain.
- confidence is an integer 0-100. confidence_reasons lists the evidence that supports it
  (e.g. "Pod state = CrashLoopBackOff", "Logs show DATABASE_URL is not set").

Reply with ONLY one JSON object, no markdown, no text before or after it, in exactly
this shape:
{
  "summary": "one or two sentences describing the overall situation",
  "overall_confidence": 0-100,
  "issues": [
    {
      "affected_resource": "Kind/name, e.g. Deployment/payment-service",
      "root_cause": "short root cause",
      "explanation": "why this happens, linking the evidence together",
      "fix": "the concrete change to make",
      "kubectl_commands": ["kubectl ...", "kubectl ..."],
      "prevention": "how to stop this happening again",
      "confidence": 0-100,
      "confidence_reasons": ["evidence 1", "evidence 2"]
    }
  ]
}
If no problems are found, return an empty "issues" list and say so in "summary"."""


def _cut(text: Any, limit: int = MAX_TEXT) -> Any:
    if isinstance(text, str) and len(text) > limit:
        return text[:limit] + "...[truncated]"
    return text


def _pods(pods: dict[str, Any]) -> dict[str, Any]:
    problematic = pods.get("problematic_pods") or []
    return {
        "total_pods": pods.get("total_pods"),
        "error": pods.get("error"),
        "problematic_pods": [
            {
                "name": p.get("name"),
                "namespace": p.get("namespace"),
                "status": p.get("status"),
                "phase": p.get("phase"),
                "owner": p.get("owner"),
                "restarts": p.get("restarts"),
                "message": _cut(p.get("message")),
                "containers": [
                    {
                        "container": c.get("container"),
                        "status": c.get("status"),
                        "image": c.get("image"),
                        "restarts": c.get("restarts"),
                        "last_termination_reason": c.get("last_termination_reason"),
                    }
                    for c in p.get("containers") or []
                ],
            }
            for p in problematic[:MAX_ITEMS]
        ],
    }


def _logs(logs: dict[str, Any]) -> list[dict[str, Any]]:
    result = []
    for c in (logs.get("containers") or [])[:MAX_ITEMS]:
        entry: dict[str, Any] = {"pod": c.get("pod"), "container": c.get("container")}
        if c.get("note"):
            entry["note"] = c["note"]
        # Logs of the crashed run ("previous") explain a crash best; fall back to current
        for which in ("previous", "current"):
            section = c.get(which) or {}
            if section.get("lines"):
                entry[f"{which}_logs"] = [_cut(line, 200) for line in section["lines"][-MAX_LOG_LINES:]]
                break
            if section.get("error"):
                entry[f"{which}_logs_error"] = _cut(section["error"], 150)
        result.append(entry)
    return result


def _events(events: dict[str, Any]) -> dict[str, Any]:
    return {
        "error": events.get("error"),
        "findings": [
            {
                "reason": e.get("reason"),
                "object": e.get("object"),
                "namespace": e.get("namespace"),
                "count": e.get("count"),
                "message": _cut(e.get("message")),
            }
            for e in (events.get("findings") or [])[:MAX_ITEMS]
        ],
    }


def _deployments(deployments: dict[str, Any]) -> dict[str, Any]:
    return {
        "total_deployments": deployments.get("total_deployments"),
        "error": deployments.get("error"),
        "unhealthy_deployments": [
            {
                "name": d.get("name"),
                "namespace": d.get("namespace"),
                "ready": f"{d.get('ready_replicas')}/{d.get('desired_replicas')}",
                "issues": [_cut(i, 200) for i in d.get("issues") or []],
            }
            for d in (deployments.get("unhealthy_deployments") or [])[:MAX_ITEMS]
        ],
    }


def _network(network: dict[str, Any]) -> dict[str, Any]:
    dns = network.get("dns") or {}
    return {
        "error": network.get("error"),
        "services_with_issues": [
            {
                "name": s.get("name"),
                "namespace": s.get("namespace"),
                "selector": s.get("selector"),
                "matching_pods": s.get("matching_pods"),
                "ready_endpoints": s.get("ready_endpoints"),
                "issues": s.get("issues"),
            }
            for s in (network.get("services_with_issues") or [])[:MAX_ITEMS]
        ],
        "dns": {"healthy": dns.get("healthy"), "issues": dns.get("issues")},
    }


def _drop_empty(value: Any) -> Any:
    """Remove None / empty values so the prompt stays short."""
    if isinstance(value, dict):
        cleaned = {k: _drop_empty(v) for k, v in value.items()}
        return {k: v for k, v in cleaned.items() if v not in (None, "", [], {})}
    if isinstance(value, list):
        return [_drop_empty(v) for v in value]
    return value


def compact_evidence(investigation: dict[str, Any]) -> dict[str, Any]:
    """The prompt 02 payload, reduced to what matters for diagnosis."""
    evidence = {
        "namespace": investigation.get("namespace") or "all namespaces",
        "pod_status": _pods(investigation.get("pods") or {}),
        "logs": _logs(investigation.get("logs") or {}),
        "events": _events(investigation.get("events") or {}),
        "deployment_health": _deployments(investigation.get("deployments") or {}),
        "networking": _network(investigation.get("network") or {}),
    }
    return _drop_empty(evidence)


def evidence_to_text(evidence: dict[str, Any]) -> str:
    text = json.dumps(evidence, indent=1, ensure_ascii=False)
    if len(text) > MAX_EVIDENCE_CHARS:
        # Still too big (a huge cluster): fall back to compact JSON, then hard cut
        text = json.dumps(evidence, separators=(",", ":"), ensure_ascii=False)
        if len(text) > MAX_EVIDENCE_CHARS:
            text = text[:MAX_EVIDENCE_CHARS] + "...[evidence truncated]"
    return text


def build_messages(investigation: dict[str, Any]) -> list[dict[str, str]]:
    """Chat messages for the LLM: system prompt + evidence."""
    evidence_text = evidence_to_text(compact_evidence(investigation))
    user_prompt = (
        "Kubernetes evidence (sections: pod_status, logs, events, deployment_health, networking):\n\n"
        f"{evidence_text}\n\n"
        "Diagnose every problem in this evidence. Reply with the JSON object only."
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
