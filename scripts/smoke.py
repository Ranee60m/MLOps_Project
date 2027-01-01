"""Check both language paths against a running agent and the same live Project 1 service."""

import argparse
import json
import re
from pathlib import Path

import httpx

from agent.contracts import Advice, Ask, Prediction
from agent.pipeline import Settings
from agent.playbook import ACTIONS, retrieve

EXPECTED_ACTION = {"ar": "support", "en": "billing"}


def verify(request: Ask, prediction: Prediction, advice: Advice, model: str, trace_id: str):
    """Check the two fixed examples against the predictor and the local playbook."""
    lang = request.language
    if advice.llm_model != model or min(advice.input_tokens, advice.output_tokens) <= 0:
        raise SystemExit(f"{lang}: unexpected model or token counts")
    if (advice.churn_probability, advice.model_version) != (
        prediction.churn_probability,
        prediction.model_version,
    ):
        raise SystemExit(f"{lang}: /ask differs from /predict")
    eligible = retrieve(request.customer, prediction.churn_probability)
    if advice.retrieved_ids != eligible:
        raise SystemExit(f"{lang}: retrieved actions differ from the playbook")
    if advice.action_id != EXPECTED_ACTION[lang] or advice.action_id not in eligible:
        raise SystemExit(f"{lang}: expected {EXPECTED_ACTION[lang]}, got {advice.action_id}")
    if advice.answer != ACTIONS[advice.action_id][lang]:
        raise SystemExit(f"{lang}: unexpected wording or language")
    if not re.fullmatch(r"[0-9a-f]{32}", trace_id) or trace_id == "0" * 32:
        raise SystemExit(f"{lang}: missing or invalid X-Trace-ID")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent-url", default="http://127.0.0.1:8102")
    settings = Settings.from_env()
    parser.add_argument("--predict-url", default=settings.predict_url)
    parser.add_argument("--model", default=settings.model)
    args = parser.parse_args()
    with httpx.Client(base_url=args.agent_url, timeout=110, trust_env=False) as client:
        health = client.get("/health").raise_for_status().json()
        if health["model"] != args.model:
            raise SystemExit(f"Expected {args.model}, agent configured for {health['model']}")
        for lang in ("ar", "en"):
            path = Path(__file__).resolve().parents[1] / "examples" / f"request-{lang}.json"
            request = json.loads(path.read_text(encoding="utf-8"))
            direct = client.post(args.predict_url, json=request["customer"]).raise_for_status()
            expected = Prediction.model_validate_json(direct.content)
            reply = client.post("/ask", json=request).raise_for_status()
            advice = Advice.model_validate_json(reply.content)
            trace_id = reply.headers.get("X-Trace-ID", "")
            verify(Ask.model_validate(request), expected, advice, args.model, trace_id)
            print(
                f"{lang} | {advice.model_version} | {advice.churn_probability} | {advice.action_id} "
                f"| {advice.llm_model} | tokens {advice.input_tokens} in, {advice.output_tokens} out "
                f"| {reply.elapsed.total_seconds():.2f}s | trace {trace_id}"
            )
            print(advice.answer)


if __name__ == "__main__":
    main()
