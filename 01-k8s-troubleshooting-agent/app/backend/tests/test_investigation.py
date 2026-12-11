"""Tests for the investigation layer. kubectl is faked, so no cluster is needed."""

import json

import pytest
from fastapi.testclient import TestClient

from app.kubernetes import executor
from app.kubernetes.executor import KubectlResult, run_kubectl
from app.kubernetes.logs import redact, summarize_log_text
from app.main import app

client = TestClient(app)

PODS = {
    "items": [
        {
            "metadata": {"name": "payment-1", "namespace": "demo", "labels": {"app": "payment"}},
            "spec": {"containers": [{"name": "app"}]},
            "status": {
                "phase": "Running",
                "containerStatuses": [
                    {
                        "name": "app",
                        "ready": False,
                        "restartCount": 5,
                        "state": {"waiting": {"reason": "CrashLoopBackOff"}},
                        "lastState": {"terminated": {"reason": "Error"}},
                    }
                ],
            },
        },
        {
            "metadata": {"name": "worker-1", "namespace": "demo", "labels": {"app": "worker"}},
            "spec": {"containers": [{"name": "w"}]},
            "status": {
                "phase": "Running",
                "containerStatuses": [
                    {
                        "name": "w",
                        "ready": False,
                        "restartCount": 3,
                        "state": {"waiting": {"reason": "CrashLoopBackOff"}},
                        "lastState": {"terminated": {"reason": "OOMKilled"}},
                    }
                ],
            },
        },
        {
            "metadata": {"name": "web-1", "namespace": "demo", "labels": {"app": "web"}},
            "spec": {"containers": [{"name": "web"}]},
            "status": {
                "phase": "Pending",
                "containerStatuses": [
                    {"name": "web", "restartCount": 0, "state": {"waiting": {"reason": "ImagePullBackOff"}}}
                ],
            },
        },
        {
            "metadata": {"name": "orders-1", "namespace": "demo", "labels": {"app": "orders"}},
            "spec": {"containers": [{"name": "web"}]},
            "status": {
                "phase": "Running",
                "conditions": [{"type": "Ready", "status": "True"}],
                "containerStatuses": [{"name": "web", "ready": True, "restartCount": 0, "state": {"running": {}}}],
            },
        },
    ]
}

EVENTS = {
    "items": [
        {
            "type": "Warning",
            "reason": "Failed",
            "message": "Failed to pull image nginx:bad",
            "count": 4,
            "involvedObject": {"kind": "Pod", "name": "web-1", "namespace": "demo"},
            "lastTimestamp": "2026-01-01T00:00:00Z",
        },
        {"type": "Normal", "reason": "Scheduled", "message": "ok", "involvedObject": {"kind": "Pod", "name": "x"}},
    ]
}

DEPLOYMENTS = {
    "items": [
        {
            "metadata": {"name": "web", "namespace": "demo"},
            "spec": {"replicas": 1},
            "status": {
                "conditions": [
                    {"type": "Available", "status": "False", "reason": "MinimumReplicasUnavailable"},
                    {"type": "Progressing", "status": "False", "reason": "ProgressDeadlineExceeded"},
                ]
            },
        },
        {
            "metadata": {"name": "orders", "namespace": "demo"},
            "spec": {"replicas": 1},
            "status": {"availableReplicas": 1, "readyReplicas": 1},
        },
    ]
}

SERVICES = {
    "items": [
        {"metadata": {"name": "orders", "namespace": "demo"}, "spec": {"type": "ClusterIP", "selector": {"app": "order"}}}
    ]
}

DNS_PODS = {"items": [{"status": {"conditions": [{"type": "Ready", "status": "True"}]}}]}


CONTEXTS = ["kind-ai-agent", "kind-other"]


def fake_config(args):
    """Answers for `kubectl config ...` (the kubeconfig has two contexts)."""
    if args[:2] == ["config", "get-contexts"]:
        return KubectlResult(command="kubectl config get-contexts", success=True, stdout="\n".join(CONTEXTS) + "\n")
    if args[:2] == ["config", "current-context"]:
        return KubectlResult(command="kubectl config current-context", success=True, stdout="kind-ai-agent\n")
    return None


def unreachable_kubectl(args, timeout=30):
    """Kubeconfig is fine, but the cluster's API server does not answer."""
    return fake_config(args) or KubectlResult(
        command="kubectl", success=False, error="The connection to the server 127.0.0.1:43473 was refused"
    )


def fake_kubectl(args, timeout=30):
    """Pretend to be kubectl: answer based on the resource requested."""
    if args[0] == "config":
        return fake_config(args)
    if args[0] == "logs":
        text = "starting\nERROR: DATABASE_URL is not set\n"
        return KubectlResult(command="kubectl logs", success=True, stdout=text)
    if args[:2] == ["get", "pods"] and "kube-system" in args:
        data = DNS_PODS
    else:
        data = {
            "pods": PODS,
            "events": EVENTS,
            "deployments": DEPLOYMENTS,
            "services": SERVICES,
            "service": {},
            "endpointslices": {"items": []},
        }[args[1]]
    return KubectlResult(command="kubectl " + " ".join(args), success=True, stdout=json.dumps(data))


@pytest.fixture
def fake_cluster(monkeypatch):
    monkeypatch.setattr(executor, "run_kubectl", fake_kubectl)
    monkeypatch.setattr("app.kubernetes.logs.run_kubectl", fake_kubectl)


def test_investigate_collects_all_sections(fake_cluster):
    response = client.post("/investigate", json={"namespace": "demo"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    inv = body["investigation"]

    statuses = {p["name"]: p["status"] for p in inv["pods"]["problematic_pods"]}
    assert statuses == {"payment-1": "CrashLoopBackOff", "worker-1": "OOMKilled", "web-1": "ImagePullBackOff"}

    payment_logs = next(c for c in inv["logs"]["containers"] if c["pod"] == "payment-1")
    assert payment_logs["previous"]["lines"] == ["ERROR: DATABASE_URL is not set"]
    web_logs = next(c for c in inv["logs"]["containers"] if c["pod"] == "web-1")
    assert "note" in web_logs

    assert inv["events"]["findings"][0]["category"] == "FailedPull"
    assert [d["name"] for d in inv["deployments"]["unhealthy_deployments"]] == ["web"]

    svc = inv["network"]["services_with_issues"][0]
    assert svc["issues"][0]["type"] == "SelectorMismatch"
    assert svc["issues"][0]["similar_pod_labels"] == ["app=orders"]
    assert inv["network"]["dns"]["healthy"] is True


def test_investigate_without_body_uses_all_namespaces(fake_cluster):
    response = client.post("/investigate")
    assert response.status_code == 200
    assert response.json()["investigation"]["namespace"] is None


def test_investigate_rejects_bad_namespace():
    response = client.post("/investigate", json={"namespace": "demo; rm -rf /"})
    assert response.status_code == 422


def test_investigate_returns_503_when_cluster_unreachable(monkeypatch):
    monkeypatch.setattr(executor, "run_kubectl", unreachable_kubectl)
    response = client.post("/investigate", json={"namespace": "demo"})
    assert response.status_code == 503


def test_executor_refuses_write_commands():
    result = run_kubectl(["delete", "pod", "x"])
    assert result.success is False
    assert "not allowed" in result.error


def test_logs_are_short_and_redacted():
    text = "\n".join(f"line {i}" for i in range(500)) + "\npassword=hunter2 failed to connect\n"
    summary = summarize_log_text(text)
    assert summary["lines"] == ["password=[REDACTED] failed to connect"]
    assert redact("postgres://user:pw@db:5432") == "postgres://user:[REDACTED]@db:5432"
