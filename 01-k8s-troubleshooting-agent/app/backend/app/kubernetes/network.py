"""Network Inspector: services, selectors, endpoints and cluster DNS."""

import difflib
from collections import defaultdict
from typing import Any

from loguru import logger

from app.kubernetes.executor import namespace_args, run_kubectl_json


def _labels_match(selector: dict[str, str], labels: dict[str, str]) -> bool:
    return all(labels.get(key) == value for key, value in selector.items())


def _similar_labels(selector: dict[str, str], pods: list[dict[str, Any]]) -> list[str]:
    """For a selector that matches nothing, suggest pod labels that look like a typo
    of it (e.g. selector app=order, pods have app=orders)."""
    hints = set()
    for key, value in selector.items():
        values = {p.get("metadata", {}).get("labels", {}).get(key) for p in pods} - {None, value}
        for close in difflib.get_close_matches(value, sorted(values), n=3, cutoff=0.8):
            hints.add(f"{key}={close}")
    return sorted(hints)


def _ready_endpoint_count(slices: list[dict[str, Any]]) -> int:
    count = 0
    for endpoint_slice in slices:
        for endpoint in endpoint_slice.get("endpoints") or []:
            # A missing "ready" condition means ready (Kubernetes API convention)
            if endpoint.get("conditions", {}).get("ready", True):
                count += len(endpoint.get("addresses", []))
    return count


def _named_ports(pods: list[dict[str, Any]]) -> set[str]:
    names = set()
    for pod in pods:
        for container in pod.get("spec", {}).get("containers", []):
            for port in container.get("ports", []) or []:
                if port.get("name"):
                    names.add(port["name"])
    return names


def _check_service(svc: dict[str, Any], pods: list[dict[str, Any]], slices: list[dict[str, Any]]) -> dict[str, Any]:
    meta = svc.get("metadata", {})
    spec = svc.get("spec", {})
    selector = spec.get("selector") or {}
    result: dict[str, Any] = {
        "name": meta.get("name"),
        "namespace": meta.get("namespace"),
        "type": spec.get("type"),
        "selector": selector,
        "matching_pods": 0,
        "ready_endpoints": 0,
        "issues": [],
    }

    if spec.get("type") == "ExternalName":
        result["note"] = "ExternalName service (DNS alias), no endpoints expected"
        return result

    ready_endpoints = _ready_endpoint_count(slices)
    result["ready_endpoints"] = ready_endpoints

    if not selector:
        # Endpoints are managed by hand (e.g. the default "kubernetes" service)
        result["note"] = "No selector; endpoints are managed manually"
        if ready_endpoints == 0:
            result["issues"].append("Service has no selector and no endpoints")
        return result

    matching = [p for p in pods if _labels_match(selector, p.get("metadata", {}).get("labels", {}))]
    result["matching_pods"] = len(matching)

    if not matching:
        issue = {"type": "SelectorMismatch", "detail": f"No pods match selector {selector}"}
        hints = _similar_labels(selector, pods)
        if hints:
            issue["similar_pod_labels"] = hints
        result["issues"].append(issue)
    elif ready_endpoints == 0:
        result["issues"].append(
            {"type": "NoReadyEndpoints", "detail": f"{len(matching)} pod(s) match but none are ready"}
        )

    # A named targetPort must exist on the selected pods
    if matching:
        names = _named_ports(matching)
        for port in spec.get("ports", []):
            target = port.get("targetPort")
            if isinstance(target, str) and target not in names:
                result["issues"].append(
                    {"type": "TargetPortMismatch", "detail": f"targetPort '{target}' is not a named port on the pods"}
                )

    return result


def _check_dns() -> dict[str, Any]:
    """Is cluster DNS (CoreDNS / kube-dns) running?"""
    pods, error = run_kubectl_json(["get", "pods", "-n", "kube-system", "-l", "k8s-app=kube-dns"])
    if error:
        return {"healthy": None, "error": error}

    items = pods.get("items", [])
    ready = sum(
        1
        for p in items
        if any(c.get("type") == "Ready" and c.get("status") == "True" for c in p.get("status", {}).get("conditions", []))
    )
    _, svc_error = run_kubectl_json(["get", "service", "kube-dns", "-n", "kube-system"])

    issues = []
    if not items:
        issues.append("No DNS pods found (label k8s-app=kube-dns in kube-system)")
    elif ready == 0:
        issues.append("No DNS pods are ready, so service names will not resolve")
    if svc_error:
        issues.append("kube-dns service not found in kube-system")

    return {"healthy": not issues, "dns_pods": len(items), "dns_pods_ready": ready, "issues": issues, "error": None}


def inspect_network(namespace: str | None = None) -> dict[str, Any]:
    """Check every service for selector / endpoint problems, plus cluster DNS."""
    ns = namespace_args(namespace)
    services, svc_error = run_kubectl_json(["get", "services"] + ns)
    if svc_error:
        return {"healthy": None, "total_services": 0, "services_with_issues": [], "dns": {}, "error": svc_error}

    pods, pod_error = run_kubectl_json(["get", "pods"] + ns)
    slices, slice_error = run_kubectl_json(["get", "endpointslices"] + ns)

    pods_by_ns: dict[str, list] = defaultdict(list)
    for pod in (pods or {}).get("items", []):
        pods_by_ns[pod["metadata"]["namespace"]].append(pod)

    slices_by_svc: dict[tuple, list] = defaultdict(list)
    for endpoint_slice in (slices or {}).get("items", []):
        meta = endpoint_slice.get("metadata", {})
        svc_name = meta.get("labels", {}).get("kubernetes.io/service-name")
        slices_by_svc[(meta.get("namespace"), svc_name)].append(endpoint_slice)

    checked = []
    for svc in services.get("items", []):
        svc_ns = svc["metadata"]["namespace"]
        checked.append(_check_service(svc, pods_by_ns[svc_ns], slices_by_svc[(svc_ns, svc["metadata"]["name"])]))

    with_issues = [s for s in checked if s["issues"]]
    dns = _check_dns()
    logger.info("Network inspector: {} services, {} with issues", len(checked), len(with_issues))

    return {
        "healthy": not with_issues and dns.get("healthy") is not False,
        "total_services": len(checked),
        "services_with_issues": with_issues,
        "dns": dns,
        "error": pod_error or slice_error,
    }
