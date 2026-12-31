import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from agent.main import create_app
from agent.pipeline import Settings
from agent.playbook import ACTIONS

CONFIG = Settings("http://part1/predict", "http://llm:11434", "example:local")
PREDICTION = {"churn_probability": 0.827, "model_version": "abc1234"}


def example(language="ar"):
    path = Path(__file__).parents[1] / "examples" / f"request-{language}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def generation(action="support"):
    return {
        "model": CONFIG.model,
        "done": True,
        "message": {"role": "assistant", "content": json.dumps({"action": action})},
        "prompt_eval_count": 91,
        "eval_count": 8,
    }


def client_for(handler):
    return TestClient(create_app(CONFIG, httpx.MockTransport(handler)))


def no_calls(request):
    pytest.fail("An invalid request or health check should not call a dependency")


def test_health_is_local():
    with client_for(no_calls) as client:
        assert client.get("/health").json() == {"status": "ok", "model": "example:local"}


@pytest.mark.parametrize(
    "language,probability,action,default",
    [("ar", 0.5, "support", "follow_up"), ("en", 0.012, "billing", "routine")],
)
def test_agent_contract(language, probability, action, default):
    body = example(language)
    calls = []

    def upstream(request):
        calls.append(str(request.url))
        assert request.method == "POST"
        payload = json.loads(request.content)
        if request.url.host == "part1":
            assert payload == body["customer"]
            return httpx.Response(200, json={**PREDICTION, "churn_probability": probability})
        assert payload["model"] == CONFIG.model
        assert payload["stream"] is False
        data = json.loads(payload["messages"][1]["content"])
        assert data["question"] == body["question"]
        assert data["churn_probability"] == probability
        assert "customer" not in data
        assert list(data["actions"]) == payload["format"]["properties"]["action"]["enum"]
        assert default in data["actions"]
        assert ("support" in data["actions"]) == bool(body["customer"]["support_calls"])
        return httpx.Response(200, json=generation(action))

    with client_for(upstream) as client:
        result = client.post("/ask", json=body)
    assert calls == [CONFIG.predict_url, f"{CONFIG.ollama_url}/api/chat"]
    assert result.status_code == 200
    data = result.json()
    assert data["answer"] == ACTIONS[action][language]
    assert data["churn_probability"] == probability
    assert data["model_version"] == "abc1234"
    assert data["llm_model"] == CONFIG.model
    assert data["action_id"] == action
    assert action in data["retrieved_ids"]
    assert (data["input_tokens"], data["output_tokens"]) == (91, 8)


@pytest.mark.parametrize(
    "field,value",
    [
        ("tenure_months", -1),
        ("tenure_months", 121),
        ("monthly_charges", 0),
        ("monthly_charges", 1001),
        ("contract", "weekly"),
        ("internet_service", "other"),
        ("support_calls", 51),
        ("support_calls", True),
        ("extra", "private"),
    ],
)
def test_invalid_customer(field, value):
    body = example()
    body["customer"][field] = value
    with client_for(no_calls) as client:
        result = client.post("/ask", json=body)
    assert result.status_code == 422
    assert result.json() == {"detail": "Invalid request"}


@pytest.mark.parametrize(
    "change", [{"language": "fr"}, {"question": "   "}, {"question": "x" * 301}, {"url": "private"}]
)
def test_invalid_body(change):
    with client_for(no_calls) as client:
        response = client.post("/ask", json={**example(), **change})
    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid request"}


@pytest.mark.parametrize("dependency", ["predict", "ollama"])
@pytest.mark.parametrize("failure,expected", [("timeout", 504), ("offline", 502), ("bad_json", 502)])
def test_dependency_failure(dependency, failure, expected):
    def upstream(request):
        if request.url.host == "part1" and dependency == "ollama":
            return httpx.Response(200, json=PREDICTION)
        if failure == "timeout":
            raise httpx.ReadTimeout("sensitive upstream details")
        if failure == "offline":
            return httpx.Response(503, text="sensitive upstream details")
        return httpx.Response(200, text="invalid json")

    with client_for(upstream) as client:
        response = client.post("/ask", json=example())
    assert response.status_code == expected
    assert response.json() == {"detail": f"{dependency} failed"}


@pytest.mark.parametrize("number", [-0.001, 1.001, "0.3", None])
def test_do_not_use_invalid_probability(number):
    def upstream(request):
        assert request.url.host == "part1"
        return httpx.Response(200, json={**PREDICTION, "churn_probability": number})

    with client_for(upstream) as client:
        assert client.post("/ask", json=example()).status_code == 502


@pytest.mark.parametrize(
    "output",
    [
        generation("connection"),
        generation("invented"),
        {**generation(), "model": "wrong:tag"},
        {k: v for k, v in generation().items() if k != "model"},
        {**generation(), "done": False},
        {**generation(), "message": {"content": '{"action":"billing","score":0.1}'}},
        {**generation(), "message": {}},
        {**generation(), "eval_count": -1},
    ],
)
def test_unusable_generation_is_rejected(output):
    body = example()
    body["customer"]["internet_service"] = "none"

    def upstream(request):
        data = PREDICTION if request.url.host == "part1" else output
        return httpx.Response(200, json=data)

    with client_for(upstream) as client:
        response = client.post("/ask", json=body)
    assert response.status_code == 502
    assert response.json() == {"detail": "ollama failed"}
