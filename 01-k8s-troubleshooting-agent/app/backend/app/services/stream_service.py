"""Realtime investigation for GET /investigate/stream (Server-Sent Events).

Runs the SAME inspectors and AI agent as POST /investigate, one step at a time,
and sends an event after each step:

    event: step       data: {"step": "Checking Pods", "status": "running"}
    event: step       data: {"step": "Checking Pods", "status": "done"}
    ...
    event: diagnosis  data: {...same JSON as POST /investigate..., "history_id": 7}

or, if the investigation could not run:

    event: failed     data: {"code", "title", "message", "hints", "details", "errors"}

Every kubectl call runs with `--context <cluster>` (validated against the kubeconfig).
If nothing unhealthy is found, the AI step is skipped ("skipped" status).

Each blocking step runs in a worker thread. While it runs (the AI step can take
minutes) a ": keep-alive" SSE comment is sent every 15 s so proxies and the
browser keep the connection open.
"""

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from typing import Any

from loguru import logger

from app.core.friendly_errors import FriendlyError, from_kubectl_errors
from app.kubernetes.clusters import ClusterError, resolve_cluster
from app.kubernetes.executor import in_context
from app.kubernetes.inspectors import (
    analyze_events,
    collect_logs,
    inspect_deployments,
    inspect_network,
    inspect_pods,
)
from app.models.investigation import InvestigateResponse
from app.services import history_service
from app.services.diagnosis_service import cluster_unreachable, diagnose, should_skip_ai
from app.services.investigation_service import section_errors

KEEPALIVE_SECONDS = 15.0

STEP_PODS = "Checking Pods"
STEP_LOGS = "Reading Logs"
STEP_EVENTS = "Analyzing Events"
STEP_DEPLOYMENTS = "Inspecting Deployments"
STEP_NETWORK = "Checking Networking"
STEP_AI = "AI Reasoning"
STEP_ROOT_CAUSE = "Root Cause Found"
STEPS = [STEP_PODS, STEP_LOGS, STEP_EVENTS, STEP_DEPLOYMENTS, STEP_NETWORK, STEP_AI, STEP_ROOT_CAUSE]


def sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


def step_event(step: str, status: str, detail: str | None = None) -> str:
    data: dict[str, Any] = {"step": step, "status": status}
    if detail:
        data["detail"] = detail
    return sse("step", data)


def failed_event(friendly: FriendlyError, errors: dict[str, str] | None = None) -> str:
    return sse("failed", {**friendly.to_dict(), "errors": errors or {}})


class _Holder:
    value: Any = None


async def _run_blocking(fn: Callable[[], Any], holder: _Holder) -> AsyncIterator[str]:
    """Run fn() in a thread; yield keep-alive comments until it finishes; store the result."""
    task = asyncio.ensure_future(asyncio.to_thread(fn))
    while True:
        done, _ = await asyncio.wait({task}, timeout=KEEPALIVE_SECONDS)
        if done:
            holder.value = task.result()  # re-raises if fn raised
            return
        yield ": keep-alive\n\n"


def _section_detail(name: str, section: dict[str, Any]) -> str | None:
    """Short human summary shown next to a step."""
    if section.get("error"):
        return f"Error: {str(section['error'])[:150]}"
    if name == "pods":
        return f"{len(section.get('problematic_pods') or [])} failing of {section.get('total_pods', 0)} pods"
    if name == "logs":
        return f"Logs read from {section.get('pods_checked', 0)} failing pod(s)"
    if name == "events":
        return f"{section.get('total_warning_events', 0)} warning event(s)"
    if name == "deployments":
        bad = len(section.get("unhealthy_deployments") or [])
        return f"{bad} unhealthy of {section.get('total_deployments', 0)} deployments"
    if name == "network":
        return f"{len(section.get('services_with_issues') or [])} Service(s) with problems"
    return None


async def investigation_events(namespace: str | None, requested_cluster: str | None) -> AsyncIterator[str]:
    """The SSE stream for one investigation. `requested_cluster` None = current context."""
    scope = namespace or "all namespaces"
    yield "retry: 86400000\n\n"  # ask the browser not to auto-reconnect (that would start a new investigation)

    try:
        # 1. Which cluster? Only a context that exists in the kubeconfig is accepted.
        holder = _Holder()
        try:
            async for keepalive in _run_blocking(lambda: resolve_cluster(requested_cluster), holder):
                yield keepalive
        except ClusterError as exc:
            history_service.save_failure(requested_cluster or "unknown", namespace, exc.friendly.title)
            yield failed_event(exc.friendly)
            return
        cluster: str = holder.value
        logger.info("Streaming investigation started ({}, cluster {})", scope, cluster)

        # 2. Evidence, one step at a time, every kubectl call with --context <cluster>
        sections: dict[str, Any] = {}
        evidence_steps: list[tuple[str, str, Callable[[], Any]]] = [
            (STEP_PODS, "pods", lambda: inspect_pods(namespace)),
            # logs only for pods that are failing (same as run_investigation)
            (STEP_LOGS, "logs", lambda: collect_logs(sections["pods"]["problematic_pods"])),
            (STEP_EVENTS, "events", lambda: analyze_events(namespace)),
            (STEP_DEPLOYMENTS, "deployments", lambda: inspect_deployments(namespace)),
            (STEP_NETWORK, "network", lambda: inspect_network(namespace)),
        ]
        for step, name, fn in evidence_steps:
            yield step_event(step, "running")
            holder = _Holder()
            async for keepalive in _run_blocking(in_context(cluster, fn), holder):
                yield keepalive
            sections[name] = holder.value
            status = "error" if holder.value.get("error") else "done"
            yield step_event(step, status, _section_detail(name, holder.value))

        investigation = {"namespace": namespace, **sections}
        errors = section_errors(investigation)
        if cluster_unreachable(errors):
            friendly = from_kubectl_errors(errors)
            history_service.save_failure(cluster, namespace, friendly.title)
            yield failed_event(friendly, errors)
            return

        # 3. AI reasoning (skipped when nothing is unhealthy)
        if should_skip_ai(investigation, errors):
            yield step_event(STEP_AI, "skipped", "No unhealthy resources found, so no AI call needed")
        else:
            yield step_event(STEP_AI, "running", "Asking the AI model (this can take a few minutes)")
        holder = _Holder()
        async for keepalive in _run_blocking(lambda: diagnose(investigation, errors, cluster=cluster), holder):
            yield keepalive
        response: InvestigateResponse = holder.value

        if response.ai_skipped:
            yield step_event(STEP_ROOT_CAUSE, "done", "Cluster appears healthy")
        elif response.diagnosis is None:
            yield step_event(STEP_AI, "error", "The AI analysis did not finish")
            yield step_event(STEP_ROOT_CAUSE, "error", "No diagnosis: see the evidence summary")
        else:
            yield step_event(STEP_AI, "done", f"Answered by {response.model_used}")
            count = len(response.diagnosis.issues)
            yield step_event(STEP_ROOT_CAUSE, "done", f"{count} issue(s) found" if count else "No problems found")

        history_id = history_service.save_result(response, cluster)
        yield sse("diagnosis", {**response.model_dump(mode="json"), "history_id": history_id})
        logger.info("Streaming investigation finished ({}, cluster {})", scope, cluster)
    except asyncio.CancelledError:
        logger.info("Client closed the investigation stream ({})", scope)
        raise
    except Exception:  # noqa: BLE001 - always end the stream with a clear event
        logger.exception("Streaming investigation crashed")
        yield failed_event(
            FriendlyError(
                code="internal_error",
                title="Something went wrong",
                message="The investigation stopped because of an unexpected server error.",
                hints=["Try again", "Check the backend logs: docker compose logs backend"],
            )
        )
