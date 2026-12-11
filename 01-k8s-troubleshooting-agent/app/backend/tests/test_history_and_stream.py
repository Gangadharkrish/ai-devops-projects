"""History (SQLite) and the SSE investigation stream. kubectl and the LLM are faked."""

import json

from fastapi.testclient import TestClient

from app.ai import agent
from app.ai.llm_client import LLMError
from app.db import database
from app.kubernetes import executor
from app.main import app
from app.services import stream_service
from tests.test_investigation import fake_cluster, unreachable_kubectl  # noqa: F401 - pytest fixture

client = TestClient(app)


def parse_sse(text: str) -> list[tuple[str, dict]]:
    """[(event_name, data)] from an SSE body. Comments (": ...") are skipped."""
    events = []
    for block in text.split("\n\n"):
        name, data = "message", None
        for line in block.splitlines():
            if line.startswith("event: "):
                name = line[len("event: "):]
            elif line.startswith("data: "):
                data = json.loads(line[len("data: "):])
        if data is not None:
            events.append((name, data))
    return events


# ---------- History ----------


def test_history_starts_empty():
    response = client.get("/history")
    assert response.status_code == 200
    assert response.json() == []


def test_post_investigate_is_saved_in_history(fake_cluster):  # noqa: F811
    client.post("/investigate", json={"namespace": "demo"})
    rows = client.get("/history").json()
    assert len(rows) == 1
    row = rows[0]
    assert row["namespace"] == "demo"
    assert row["root_cause"] == "DATABASE_URL missing"  # top issue
    assert row["issue_count"] == 1
    assert row["confidence"] == 92
    assert row["model_used"] == "fake/model"
    assert row["status"] == "success"
    assert row["cluster"] == "kind-ai-agent"
    assert row["timestamp"].endswith(("Z", "+00:00"))  # UTC, so the browser shows local time correctly


def test_history_returns_20_newest_first(fake_cluster):  # noqa: F811
    for _ in range(22):
        client.post("/investigate", json={"namespace": "demo", "analyze": False})
    rows = client.get("/history").json()
    assert len(rows) == 20
    assert rows[0]["id"] > rows[-1]["id"]


def test_ai_failure_saved_as_partial(fake_cluster, monkeypatch):  # noqa: F811
    monkeypatch.setattr(agent, "chat_json", lambda m, p: (_ for _ in ()).throw(LLMError("all models failed")))
    client.post("/investigate", json={"namespace": "demo"})
    row = client.get("/history").json()[0]
    assert row["status"] == "partial"
    assert row["root_cause"] == "AI analysis failed"
    assert row["confidence"] is None


def test_unreachable_cluster_saved_as_failed(monkeypatch):
    monkeypatch.setattr(executor, "run_kubectl", unreachable_kubectl)
    assert client.post("/investigate", json={"namespace": "demo"}).status_code == 503
    row = client.get("/history").json()[0]
    assert row["status"] == "failed"
    assert row["root_cause"] == "Unable to connect to Kubernetes cluster"
    assert row["cluster"] == "kind-ai-agent"


def test_history_unavailable_is_clean_503(monkeypatch):
    monkeypatch.setattr(database, "_engine", None)
    response = client.get("/history")
    assert response.status_code == 503
    # and investigations still work without history
    assert client.get("/health").status_code == 200


# ---------- SSE stream ----------


def test_stream_sends_every_step_then_diagnosis(fake_cluster):  # noqa: F811
    response = client.get("/investigate/stream", params={"namespace": "demo"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(response.text)

    done_steps = [d["step"] for name, d in events if name == "step" and d["status"] == "done"]
    assert done_steps == stream_service.STEPS
    name, result = events[-1]
    assert name == "diagnosis"
    assert result["status"] == "success"
    assert result["diagnosis"]["issues"][0]["root_cause"] == "DATABASE_URL missing"
    assert result["investigation"]["pods"]["total_pods"] == 4  # same shape as POST /investigate
    assert result["history_id"] == client.get("/history").json()[0]["id"]


def test_stream_ai_failure_still_returns_evidence(fake_cluster, monkeypatch):  # noqa: F811
    monkeypatch.setattr(agent, "chat_json", lambda m, p: (_ for _ in ()).throw(LLMError("all models failed")))
    events = parse_sse(client.get("/investigate/stream", params={"namespace": "demo"}).text)
    ai_steps = [d for name, d in events if name == "step" and d["step"] == "AI Reasoning"]
    assert ai_steps[-1]["status"] == "error"
    name, result = events[-1]
    assert name == "diagnosis"
    assert result["status"] == "partial"
    assert result["diagnosis"] is None
    assert result["errors"]["ai"] == "all models failed"
    assert len(result["investigation"]["pods"]["problematic_pods"]) == 3


def test_stream_unreachable_cluster_sends_failed(monkeypatch):
    monkeypatch.setattr(executor, "run_kubectl", unreachable_kubectl)
    events = parse_sse(client.get("/investigate/stream", params={"namespace": "demo"}).text)
    name, data = events[-1]
    assert name == "failed"
    assert data["code"] == "cluster_unreachable"
    assert data["title"] == "Unable to connect to Kubernetes cluster"
    assert any("kubeconfig" in hint for hint in data["hints"])


def test_stream_sends_keepalive_while_waiting(fake_cluster, monkeypatch):  # noqa: F811
    import time

    monkeypatch.setattr(stream_service, "KEEPALIVE_SECONDS", 0.05)

    def slow_llm(messages, parse):
        time.sleep(0.3)
        from tests.conftest import FAKE_REPLY
        from app.ai.llm_client import LLMResult

        return LLMResult(value=parse(FAKE_REPLY), model="fake/model")

    monkeypatch.setattr(agent, "chat_json", slow_llm)
    text = client.get("/investigate/stream", params={"namespace": "demo"}).text
    assert ": keep-alive" in text
    assert parse_sse(text)[-1][0] == "diagnosis"


def test_stream_rejects_bad_params():
    assert client.get("/investigate/stream", params={"namespace": "Bad;ns"}).status_code == 422
    assert client.get("/investigate/stream", params={"cluster": "x y"}).status_code == 422
