"""End-to-end test against a REAL cluster and the REAL AI (opt-in).

Uses the 4 broken apps in ../../test-scenarios/broken-apps.yaml (namespace "demo"):

    kubectl apply -f ../../test-scenarios/broken-apps.yaml      # from app/backend
    docker compose up -d                                       # backend on :8000
    RUN_E2E=1 pytest tests/e2e -v

Skipped in normal test runs. Free AI models can be slow or busy: one investigation
can take several minutes, and the AI test fails with the model error if none answered.
"""

import os
import re

import httpx
import pytest

pytestmark = pytest.mark.skipif(os.getenv("RUN_E2E") != "1", reason="set RUN_E2E=1 to run against a real cluster")

API = os.getenv("E2E_API_URL", "http://localhost:8000")
CLUSTER = os.getenv("E2E_CLUSTER")  # default: the backend's current context

# resource -> (expected pod/service status in the evidence, words the AI root cause or fix must mention)
SCENARIOS = {
    "payment-service": ("CrashLoopBackOff", r"DATABASE_URL|env"),  # 1. missing env variable
    "frontend": ("ImagePullBackOff", r"image|tag"),  # 2. wrong image tag
    "report-worker": ("OOMKilled", r"memory|OOM"),  # 3. low memory limit
    "orders": ("SelectorMismatch", r"selector|label"),  # 4. Service selector mismatch
}


@pytest.fixture(scope="module")
def result() -> dict:
    """One real investigation of namespace demo, shared by the tests below."""
    params = {"cluster": CLUSTER} if CLUSTER else {}
    response = httpx.post(f"{API}/investigate", params=params, json={"namespace": "demo"}, timeout=900)
    assert response.status_code == 200, response.text[:500]
    return response.json()


def test_evidence_finds_all_four_failures(result):
    inv = result["investigation"]
    pod_status = {p["name"].rsplit("-", 2)[0]: p["status"] for p in inv["pods"]["problematic_pods"]}
    assert pod_status.get("payment-service") == "CrashLoopBackOff"
    assert pod_status.get("frontend") in ("ImagePullBackOff", "ErrImagePull")
    # OOMKilled shows as the last termination reason; the pod status may read CrashLoopBackOff in between
    assert pod_status.get("report-worker") in ("OOMKilled", "CrashLoopBackOff")
    services = {s["name"]: s for s in inv["network"]["services_with_issues"]}
    assert services["orders"]["issues"][0]["type"] == "SelectorMismatch"


def test_ai_diagnoses_each_scenario(result):
    assert result["diagnosis"], f"AI analysis failed: {result['errors'].get('ai')}"
    issues = result["diagnosis"]["issues"]
    for resource, (_, expected) in SCENARIOS.items():
        matching = [i for i in issues if resource in i["affected_resource"]]
        assert matching, f"no issue for {resource}; got {[i['affected_resource'] for i in issues]}"
        text = " ".join(f"{i['root_cause']} {i['fix']}" for i in matching)
        assert re.search(expected, text, re.IGNORECASE), f"{resource}: unexpected diagnosis: {text[:300]}"
        assert all(i["kubectl_commands"] for i in matching), f"{resource}: no kubectl command suggested"


def test_history_saved(result):
    rows = httpx.get(f"{API}/history", timeout=10).json()
    assert rows and rows[0]["namespace"] == "demo"
    assert rows[0]["cluster"] == result["cluster"]
