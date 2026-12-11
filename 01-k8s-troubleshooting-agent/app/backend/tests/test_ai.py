"""Tests for the AI layer. OpenRouter is faked, so no key or network is needed."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai import agent, llm_client
from app.ai.analyzer import extract_json, parse_diagnosis
from app.ai.llm_client import LLMError, chat_json
from app.ai.prompt_builder import MAX_EVIDENCE_CHARS, build_messages, compact_evidence
from app.core.config import Settings
from app.main import app
from tests.conftest import FAKE_REPLY
from tests.test_investigation import fake_cluster  # noqa: F401 - pytest fixture

client = TestClient(app)


# ---------- Root Cause Analyzer: parsing the LLM reply ----------


def test_extract_json_from_reasoning_model_output():
    text = "<think>Let me look... {not json}</think>\nSure! Here it is:\n```json\n" + FAKE_REPLY + "\n```\nHope this helps."
    assert extract_json(text)["issues"][0]["root_cause"] == "DATABASE_URL missing"


def test_parse_diagnosis_is_forgiving_about_formats():
    reply = '{"summary": "s", "issues": [{"affected_resource": "Pod/x", "root_cause": "r", "explanation": "e",' \
            ' "fix": "f", "kubectl_commands": "kubectl get pods", "confidence": "85%", "confidence_reasons": ["a"]}]}'
    diagnosis = parse_diagnosis(reply)
    assert diagnosis.issues[0].confidence == 85
    assert diagnosis.issues[0].kubectl_commands == ["kubectl get pods"]
    assert diagnosis.overall_confidence == 85


def test_parse_diagnosis_rejects_garbage():
    with pytest.raises(ValueError):
        parse_diagnosis("I think the pod is broken.")
    with pytest.raises(ValueError):
        parse_diagnosis('{"summary": "s", "issues": [{"root_cause": "only this"}]}')


def test_confidence_capped_without_evidence():
    reply = '{"summary": "s", "issues": [{"affected_resource": "Pod/x", "root_cause": "r", "explanation": "e",' \
            ' "fix": "f", "confidence": 99}]}'
    assert parse_diagnosis(reply).issues[0].confidence == 50


# ---------- Prompt Builder ----------


def test_prompt_contains_all_sections_and_stays_small():
    long_line = "x" * 5000
    investigation = {
        "namespace": "demo",
        "pods": {"problematic_pods": [{"name": f"p{i}", "status": "CrashLoopBackOff", "message": long_line} for i in range(100)]},
        "logs": {"containers": [{"pod": "p0", "container": "c", "previous": {"lines": [long_line] * 50}}]},
        "events": {"findings": [{"reason": "BackOff", "message": long_line}] * 100},
        "deployments": {"unhealthy_deployments": [{"name": "d", "issues": ["Only 0/1 replicas available"]}]},
        "network": {"services_with_issues": [], "dns": {"healthy": True}},
    }
    evidence = compact_evidence(investigation)
    assert set(evidence) >= {"pod_status", "logs", "events", "deployment_health", "networking"}
    messages = build_messages(investigation)
    assert messages[0]["role"] == "system" and "Senior Kubernetes SRE" in messages[0]["content"]
    assert len(messages[1]["content"]) < MAX_EVIDENCE_CHARS + 500


# ---------- LLM Client: model fallback ----------


@pytest.fixture
def two_models(monkeypatch):
    settings = Settings(openrouter_api_key="sk-test-secret", openrouter_model="model-a, model-b")
    monkeypatch.setattr(llm_client, "get_settings", lambda: settings)


def _response(status, json_body=None):
    return httpx.Response(status, json=json_body or {}, request=httpx.Request("POST", "http://x"))


def _ok(text):
    return _response(200, {"choices": [{"message": {"content": text}}]})


def test_falls_back_on_timeout_and_bad_json(monkeypatch, two_models):
    def fake_post(client, model, messages, deadline):
        if model == "model-a":
            raise httpx.ReadTimeout("slow")
        return _ok("no json here")

    monkeypatch.setattr(llm_client, "_post", fake_post)
    with pytest.raises(LLMError) as exc:
        chat_json([], parse_diagnosis)
    assert "model-a: timeout" in str(exc.value) and "model-b: invalid answer" in str(exc.value)


def test_bad_key_stops_immediately_and_is_never_leaked(monkeypatch, two_models, capfd):
    calls = []

    def fake_post(client, model, messages, deadline):
        calls.append(model)
        return _response(401)

    monkeypatch.setattr(llm_client, "_post", fake_post)
    with pytest.raises(LLMError) as exc:
        chat_json([], parse_diagnosis)
    assert calls == ["model-a"]
    assert "sk-test-secret" not in str(exc.value)
    out, err = capfd.readouterr()
    assert "sk-test-secret" not in out + err


def test_missing_key_is_a_clean_error(monkeypatch):
    monkeypatch.setattr(llm_client, "get_settings", lambda: Settings(openrouter_api_key="", openrouter_model="m"))
    with pytest.raises(LLMError, match="OPENROUTER_API_KEY"):
        chat_json([], parse_diagnosis)


# ---------- POST /investigate with AI ----------


def test_investigate_returns_diagnosis(fake_cluster):  # noqa: F811
    body = client.post("/investigate", json={"namespace": "demo"}).json()
    assert body["status"] == "success"
    assert body["model_used"] == "fake/model"
    issue = body["diagnosis"]["issues"][0]
    assert issue["root_cause"] == "DATABASE_URL missing"
    assert issue["confidence"] == 92
    assert body["investigation"]["pods"]["total_pods"] == 4


def test_investigate_ai_failure_is_clean(fake_cluster, monkeypatch):  # noqa: F811
    def failing(messages, parse):
        raise LLMError("No AI model could produce a diagnosis (m: HTTP 429)")

    monkeypatch.setattr(agent, "chat_json", failing)
    response = client.post("/investigate", json={"namespace": "demo"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "partial"
    assert body["diagnosis"] is None
    assert "HTTP 429" in body["errors"]["ai"]
    assert body["investigation"]["pods"]["total_pods"] == 4  # evidence still returned


def test_investigate_can_skip_ai(fake_cluster):  # noqa: F811
    body = client.post("/investigate", json={"namespace": "demo", "analyze": False}).json()
    assert body["status"] == "success"
    assert body["diagnosis"] is None and body["model_used"] is None


def test_429_waits_and_retries_same_model_once(monkeypatch, two_models):
    calls = []
    monkeypatch.setattr(llm_client, "RETRY_429_WAIT_SECONDS", 0)

    def fake_post(client, model, messages, deadline):
        calls.append(model)
        return _response(429) if len(calls) == 1 else _ok(FAKE_REPLY)

    monkeypatch.setattr(llm_client, "_post", fake_post)
    assert chat_json([], parse_diagnosis).model == "model-a"
    assert calls == ["model-a", "model-a"]


def test_429_twice_moves_to_next_model(monkeypatch, two_models):
    calls = []
    monkeypatch.setattr(llm_client, "RETRY_429_WAIT_SECONDS", 0)

    def fake_post(client, model, messages, deadline):
        calls.append(model)
        return _response(429) if model == "model-a" else _ok(FAKE_REPLY)

    monkeypatch.setattr(llm_client, "_post", fake_post)
    assert chat_json([], parse_diagnosis).model == "model-b"
    assert calls == ["model-a", "model-a", "model-b"]


def test_json_in_reasoning_field_is_used(monkeypatch, two_models):
    def fake_post(client, model, messages, deadline):
        return _response(200, {"choices": [{"message": {"content": "", "reasoning": "Thinking... " + FAKE_REPLY}}]})

    monkeypatch.setattr(llm_client, "_post", fake_post)
    result = chat_json([], parse_diagnosis)
    assert result.value.issues[0].root_cause == "DATABASE_URL missing"


def test_request_asks_for_json(monkeypatch, two_models):
    sent = {}

    def handler(request: httpx.Request):
        import json as _json

        sent.update(_json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": FAKE_REPLY}}]})

    real_client = httpx.Client
    monkeypatch.setattr(
        llm_client.httpx, "Client", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw)
    )
    chat_json([], parse_diagnosis)
    assert sent["response_format"] == {"type": "json_object"}
    assert sent["max_tokens"] >= 2000


def test_unusable_reply_is_logged(monkeypatch, two_models):
    from loguru import logger

    lines = []
    sink = logger.add(lines.append, level="WARNING")
    monkeypatch.setattr(llm_client, "_post", lambda c, m, msgs, d: _ok("Sorry, I cannot help with that."))
    try:
        with pytest.raises(LLMError):
            chat_json([], parse_diagnosis)
    finally:
        logger.remove(sink)
    text = "".join(lines)
    assert "Sorry, I cannot help with that." in text
    assert "sk-test-secret" not in text
