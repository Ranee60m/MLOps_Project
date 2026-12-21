import pytest

from agent.contracts import Prediction
from agent.pipeline import chat_payload
from agent.playbook import retrieve
from scripts.benchmark import CASES, make_request, summarize


def test_unit_cost_uses_wall_time_and_preserves_incorrect_cases():
    rows = [
        {
            "lang": "ar",
            "actual": "billing",
            "expected": "billing",
            "input_tokens": 40,
            "output_tokens": 6,
            "seconds": 1.0,
        },
        {
            "lang": "en",
            "actual": "billing",
            "expected": "support",
            "input_tokens": 10,
            "output_tokens": 8,
            "seconds": 3.0,
        },
    ]
    result = summarize(rows, 0.18)
    assert result["correct"] == result["arabic_correct"] == 1
    assert result["mean_input_tokens"] == 25
    assert result["mean_output_tokens"] == 7
    assert result["usd_per_request"] == pytest.approx(0.0001)
    assert result["usd_per_1000"] == pytest.approx(0.1)


@pytest.mark.parametrize("lang,expected,question", CASES)
def test_both_variants_offer_same_actions(lang, expected, question):
    ask = make_request(lang, expected, question)
    prediction = Prediction(churn_probability=0.8, model_version="test")
    ids = retrieve(ask.customer, prediction.churn_probability)
    assert expected in ids
    full = chat_payload(ask, prediction, ids, "test", compact=False)
    compact = chat_payload(ask, prediction, ids, "test", compact=True)
    assert full["format"] == compact["format"]
    assert full["options"] == compact["options"]
    assert full["messages"][0] == compact["messages"][0]
    assert len(compact["messages"][1]["content"]) < len(full["messages"][1]["content"])
