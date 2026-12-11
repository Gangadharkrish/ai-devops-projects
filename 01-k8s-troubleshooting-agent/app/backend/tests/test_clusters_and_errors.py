"""Cluster picker (--context), friendly errors and the healthy empty state.

kubectl and the LLM are faked: no cluster or key needed.
"""

import json

import pytest
from fastapi.testclient import TestClient

from app.ai import agent
from app.core.friendly_errors import from_kubectl_errors
from app.kubernetes import executor
from app.kubernetes.executor import KubectlResult, _build_command, run_kubectl, use_context
from app.main import app
from app.services.diagnosis_service import HEALTHY_SUMMARY, should_skip_ai
from tests.test_history_and_stream import parse_sse
from tests.test_investigation import fake_cluster, fake_config, fake_kubectl  # noqa: F401 - pytest fixture

client = TestClient(app)


def _no_llm(*args, **kwargs):
    raise AssertionError("the AI must not be called")


# ---------- GET /clusters ----------


def test_clusters_lists_kubeconfig_contexts(fake_cluster):  # noqa: F811
    body = client.get("/clusters").json()
    assert body == {
        "clusters": [{"name": "kind-ai-agent", "current": True}, {"name": "kind-other", "current": False}],
        "current": "kind-ai-agent",
    }


@pytest.mark.parametrize(
    "error",
    [
        "error: no configuration has been provided, try setting KUBERNETES_MASTER environment variable",
        "error: open /home/appuser/.kube/config: is a directory",
    ],
)
def test_clusters_missing_kubeconfig_is_friendly(monkeypatch, error):
    monkeypatch.setattr(executor, "run_kubectl", lambda args, timeout=30: KubectlResult("kubectl", False, error=error))
    response = client.get("/clusters")
    assert response.status_code == 503
    detail = response.json()["detail"]
    assert detail["code"] == "kubeconfig_missing"
    assert detail["title"] == "No usable kubeconfig found"
    assert detail["hints"]
    assert "Traceback" not in response.text


def test_empty_kubeconfig_is_friendly(monkeypatch):
    monkeypatch.setattr(executor, "run_kubectl", lambda args, timeout=30: KubectlResult("kubectl", True, stdout=""))
    assert client.get("/clusters").json()["detail"]["code"] == "kubeconfig_missing"


# ---------- --context on every kubectl call ----------


def test_build_command_adds_context():
    with use_context("kind-other"):
        command = _build_command(["get", "pods"])
        assert command[command.index("--context") + 1] == "kind-other"
        assert command[-2:] == ["get", "pods"]
        assert "--context" not in _build_command(["config", "get-contexts"])
    assert "--context" not in _build_command(["get", "pods"])  # reset after the block


def test_kubectl_config_write_commands_are_refused():
    for args in (["config", "use-context", "x"], ["config", "set-context", "x"], ["config"], ["config", "view", "--raw"]):
        result = run_kubectl(args)
        assert result.success is False and "not allowed" in result.error


@pytest.fixture
def recording_cluster(monkeypatch):
    """Like fake_cluster, but records the --context each kubectl call would use."""
    seen = []

    def recording(args, timeout=30):
        if args[0] != "config":
            seen.append(executor._kube_context.get())
        return fake_kubectl(args, timeout)

    monkeypatch.setattr(executor, "run_kubectl", recording)
    monkeypatch.setattr("app.kubernetes.logs.run_kubectl", recording)
    return seen


def test_post_investigate_uses_chosen_cluster(recording_cluster):
    body = client.post("/investigate?cluster=kind-other", json={"namespace": "demo"}).json()
    assert body["cluster"] == "kind-other"
    assert recording_cluster and set(recording_cluster) == {"kind-other"}
    assert client.get("/history").json()[0]["cluster"] == "kind-other"


def test_stream_uses_chosen_cluster_in_every_step(recording_cluster):
    events = parse_sse(client.get("/investigate/stream", params={"namespace": "demo", "cluster": "kind-other"}).text)
    assert events[-1][0] == "diagnosis"
    assert events[-1][1]["cluster"] == "kind-other"
    # Steps run in worker threads: the context must reach every one of them
    assert recording_cluster and set(recording_cluster) == {"kind-other"}


def test_default_cluster_is_current_context(recording_cluster):
    body = client.post("/investigate", json={"namespace": "demo"}).json()
    assert body["cluster"] == "kind-ai-agent"
    assert set(recording_cluster) == {"kind-ai-agent"}


def test_unknown_cluster_is_rejected_before_kubectl_runs(recording_cluster):
    response = client.post("/investigate?cluster=prod-cluster", json={"namespace": "demo"})
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert detail["code"] == "unknown_context"
    assert "kind-ai-agent" in detail["hints"][0]
    assert recording_cluster == []  # no investigation kubectl call happened

    events = parse_sse(client.get("/investigate/stream", params={"cluster": "prod-cluster"}).text)
    assert events[-1][0] == "failed"
    assert events[-1][1]["code"] == "unknown_context"
    assert recording_cluster == []


@pytest.mark.parametrize("bad", ["-rf", "a b", "$(reboot)", "x;ls", "../etc"])
def test_cluster_param_pattern(bad, fake_cluster):  # noqa: F811
    assert client.post(f"/investigate?cluster={bad}", json={}).status_code == 422
    assert client.get("/investigate/stream", params={"cluster": bad}).status_code in (400, 422) or bad == "../etc"


# ---------- Friendly kubectl errors ----------


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        ("Unable to connect to the server: dial tcp 127.0.0.1:43473: connect: connection refused", "cluster_unreachable"),
        ("The connection to the server localhost:8080 was refused - did you specify the right host or port?", "kubeconfig_missing"),
        ("Timed out after 30s", "kubectl_timeout"),
        ("Unable to connect to the server: context deadline exceeded (Client.Timeout exceeded)", "kubectl_timeout"),
        ('Error from server (Forbidden): pods is forbidden: User "x" cannot list resource "pods"', "kubectl_forbidden"),
        ("kubectl not found on PATH", "kubectl_missing"),
        ("something strange", "cluster_unreachable"),
    ],
)
def test_kubectl_errors_become_friendly(raw, code):
    friendly = from_kubectl_errors({"pods": raw, "events": raw})
    assert friendly.code == code
    assert friendly.title and friendly.message and friendly.hints
    assert "Traceback" not in json.dumps(friendly.to_dict())


def test_kubectl_timeout_in_stream_is_friendly(monkeypatch):
    def timing_out(args, timeout=30):
        return fake_config(args) or KubectlResult("kubectl", False, error=f"Timed out after {timeout}s")

    monkeypatch.setattr(executor, "run_kubectl", timing_out)
    name, data = parse_sse(client.get("/investigate/stream", params={"namespace": "demo"}).text)[-1]
    assert name == "failed"
    assert data["code"] == "kubectl_timeout"
    assert data["title"] == "The Kubernetes cluster is not responding"


# ---------- Healthy cluster: no AI call, friendly empty state ----------

HEALTHY = {
    "pods": {"items": [{
        "metadata": {"name": "web-1", "namespace": "demo", "labels": {"app": "web"}},
        "spec": {"containers": [{"name": "web"}]},
        "status": {"phase": "Running", "conditions": [{"type": "Ready", "status": "True"}],
                   "containerStatuses": [{"name": "web", "ready": True, "restartCount": 0, "state": {"running": {}}}]},
    }]},
    "events": {"items": []},
    "deployments": {"items": [{"metadata": {"name": "web", "namespace": "demo"}, "spec": {"replicas": 1},
                               "status": {"availableReplicas": 1, "readyReplicas": 1}}]},
    "services": {"items": [{"metadata": {"name": "web", "namespace": "demo"},
                            "spec": {"type": "ClusterIP", "selector": {"app": "web"}}}]},
    "service": {},
    "endpointslices": {"items": [{
        "metadata": {"name": "web-abc", "namespace": "demo", "labels": {"kubernetes.io/service-name": "web"}},
        "endpoints": [{"addresses": ["10.244.0.5"], "conditions": {"ready": True}}],
    }]},
}


@pytest.fixture
def healthy_cluster(monkeypatch):
    def healthy(args, timeout=30):
        if args[0] == "config":
            return fake_config(args)
        if args[:2] == ["get", "pods"] and "kube-system" in args:
            data = {"items": [{"status": {"conditions": [{"type": "Ready", "status": "True"}]}}]}
        else:
            data = HEALTHY[args[1]]
        return KubectlResult(command="kubectl", success=True, stdout=json.dumps(data))

    monkeypatch.setattr(executor, "run_kubectl", healthy)
    monkeypatch.setattr("app.kubernetes.logs.run_kubectl", healthy)
    monkeypatch.setattr(agent, "chat_json", _no_llm)


def test_healthy_cluster_skips_ai(healthy_cluster):
    body = client.post("/investigate", json={"namespace": "demo"}).json()
    assert body["status"] == "success"
    assert body["ai_skipped"] is True
    assert body["diagnosis"]["summary"] == HEALTHY_SUMMARY
    assert body["diagnosis"]["issues"] == []
    row = client.get("/history").json()[0]
    assert row["root_cause"] == "Cluster appears healthy"
    assert row["confidence"] is None


def test_healthy_cluster_stream_marks_ai_skipped(healthy_cluster):
    events = parse_sse(client.get("/investigate/stream", params={"namespace": "demo"}).text)
    ai = [d for name, d in events if name == "step" and d["step"] == "AI Reasoning"]
    assert [d["status"] for d in ai] == ["skipped"]
    assert events[-1][0] == "diagnosis"
    assert events[-1][1]["ai_skipped"] is True


def test_ai_not_skipped_when_evidence_is_incomplete():
    healthy_looking = {"pods": {"problematic_pods": []}, "deployments": {}, "network": {"dns": {"healthy": True}}}
    assert should_skip_ai(healthy_looking, {}) is True
    # We couldn't read events: we don't KNOW it's healthy, so don't claim it
    assert should_skip_ai(healthy_looking, {"events": "Forbidden"}) is False
    assert should_skip_ai({**healthy_looking, "network": {"dns": {"healthy": False}}}, {}) is False
