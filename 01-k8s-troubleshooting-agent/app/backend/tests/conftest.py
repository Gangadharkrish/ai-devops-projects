import pytest

from app.ai import agent
from app.ai.llm_client import LLMResult

FAKE_REPLY = """{
  "summary": "payment-service crashes because DATABASE_URL is missing.",
  "overall_confidence": 90,
  "issues": [{
    "affected_resource": "Deployment/payment-service",
    "root_cause": "DATABASE_URL missing",
    "explanation": "The app exits at startup because DATABASE_URL is not set.",
    "fix": "Add the DATABASE_URL environment variable.",
    "kubectl_commands": ["kubectl -n demo set env deployment/payment-service DATABASE_URL=<value>"],
    "prevention": "Validate required env vars in CI.",
    "confidence": 92,
    "confidence_reasons": ["Pod state = CrashLoopBackOff", "Logs show DATABASE_URL is not set"]
  }]
}"""


@pytest.fixture(autouse=True)
def fake_llm(monkeypatch):
    """Tests never call OpenRouter (the codespace may have a real key set).

    By default the "LLM" returns FAKE_REPLY; tests can patch agent.chat_json again.
    """

    def fake_chat_json(messages, parse):
        return LLMResult(value=parse(FAKE_REPLY), model="fake/model")

    monkeypatch.setattr(agent, "chat_json", fake_chat_json)



@pytest.fixture(autouse=True)
def temp_history_db(tmp_path):
    """Each test gets its own empty SQLite history file."""
    from app.db.database import init_db

    assert init_db(f"sqlite:///{tmp_path}/test.db")
