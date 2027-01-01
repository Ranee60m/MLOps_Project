from pathlib import Path

import pytest

from agent.contracts import Advice, Ask, Prediction
from agent.playbook import ACTIONS, retrieve
from scripts.smoke import verify

MODEL = "qwen2.5:3b"
TRACE = "a" * 32


def example(language, action, score):
    path = Path(__file__).resolve().parents[1] / "examples" / f"request-{language}.json"
    request = Ask.model_validate_json(path.read_bytes())
    prediction = Prediction(churn_probability=score, model_version="demo")
    advice = Advice(
        **prediction.model_dump(),
        answer=ACTIONS[action][language],
        action_id=action,
        retrieved_ids=retrieve(request.customer, score),
        llm_model=MODEL,
        input_tokens=114,
        output_tokens=7,
    )
    return request, prediction, advice


@pytest.mark.parametrize("case", [("ar", "support", 0.8), ("en", "billing", 0.1)])
def test_examples(case):
    verify(*example(*case), MODEL, TRACE)


@pytest.mark.parametrize(
    "change",
    [
        {"action_id": "contract", "answer": ACTIONS["contract"]["en"]},
        {"retrieved_ids": ["billing"]},
        {"answer": ACTIONS["billing"]["ar"]},
        {"churn_probability": 0.2},
        {"model_version": "stale"},
        {"llm_model": "wrong-tag"},
        {"input_tokens": 0},
        {"output_tokens": 0},
    ],
)
def test_bad_smoke_result_fails(change):
    request, prediction, advice = example("en", "billing", 0.1)
    with pytest.raises(SystemExit):
        verify(request, prediction, advice.model_copy(update=change), MODEL, TRACE)


@pytest.mark.parametrize("trace_id", ["", "0" * 32, "invalid"])
def test_missing_or_invalid_trace_fails(trace_id):
    with pytest.raises(SystemExit, match="X-Trace-ID"):
        verify(*example("ar", "support", 0.8), MODEL, trace_id)
