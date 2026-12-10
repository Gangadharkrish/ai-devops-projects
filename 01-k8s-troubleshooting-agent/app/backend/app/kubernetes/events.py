"""Events Analyzer: summarizes Kubernetes Warning events."""

from collections import Counter
from typing import Any

from loguru import logger

from app.kubernetes.executor import namespace_args, run_kubectl_json

MAX_FINDINGS = 50
MAX_MESSAGE_LENGTH = 400

# Event reasons we care about, mapped to a simple category
WATCHED_REASONS = {
    "FailedScheduling": "FailedScheduling",
    "BackOff": "BackOff",
    "FailedMount": "FailedMount",
    "FailedAttachVolume": "FailedMount",
    "ErrImagePull": "ErrImagePull",
    "ImagePullBackOff": "FailedPull",
    "Unhealthy": "Unhealthy",
    "FailedCreate": "FailedCreate",
    "OOMKilling": "OOMKilled",
    "Evicted": "Evicted",
}


def _category(reason: str, message: str) -> str | None:
    if reason in WATCHED_REASONS:
        return WATCHED_REASONS[reason]
    # The kubelet reports pull problems as reason "Failed" + a message
    if reason == "Failed":
        lowered = message.lower()
        if "pull" in lowered or "image" in lowered:
            return "FailedPull"
        return "Failed"
    return None


def _last_seen(event: dict[str, Any]) -> str:
    return (
        event.get("lastTimestamp")
        or event.get("series", {}).get("lastObservedTime")
        or event.get("eventTime")
        or event.get("metadata", {}).get("creationTimestamp")
        or ""
    )


def analyze_events(namespace: str | None = None) -> dict[str, Any]:
    """Read events and group the interesting ones by object + reason."""
    data, error = run_kubectl_json(["get", "events"] + namespace_args(namespace))
    if error:
        return {"total_warning_events": 0, "summary": {}, "findings": [], "error": error}

    grouped: dict[tuple, dict[str, Any]] = {}
    warning_count = 0

    for event in data.get("items", []):
        reason = event.get("reason", "")
        message = (event.get("message") or "").strip()
        category = _category(reason, message)
        is_warning = event.get("type") == "Warning"
        if is_warning:
            warning_count += 1
        if not category and not is_warning:
            continue  # normal, uninteresting event

        obj = event.get("involvedObject") or event.get("regarding") or {}
        key = (obj.get("namespace"), obj.get("kind"), obj.get("name"), reason)
        count = event.get("count") or event.get("series", {}).get("count") or 1
        last_seen = _last_seen(event)

        finding = grouped.get(key)
        if finding is None:
            grouped[key] = {
                "category": category or "OtherWarning",
                "reason": reason,
                "namespace": obj.get("namespace"),
                "object": f"{obj.get('kind')}/{obj.get('name')}",
                "count": count,
                "message": message[:MAX_MESSAGE_LENGTH],
                "last_seen": last_seen,
            }
        else:
            finding["count"] += count
            if last_seen >= finding["last_seen"]:  # keep the newest message
                finding["message"] = message[:MAX_MESSAGE_LENGTH]
                finding["last_seen"] = last_seen

    findings = sorted(grouped.values(), key=lambda f: f["last_seen"], reverse=True)
    summary = Counter()
    for f in findings:
        summary[f["category"]] += f["count"]

    logger.info("Events analyzer: {} warning events, {} grouped findings", warning_count, len(findings))
    return {
        "total_warning_events": warning_count,
        "summary": dict(summary),
        "findings": findings[:MAX_FINDINGS],
        "error": None,
    }
