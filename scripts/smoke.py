"""Check both language paths against a running agent and the same live Project 1 service."""

import argparse
import json
from pathlib import Path

import httpx

from agent.contracts import Advice, Prediction
from agent.pipeline import Settings
from agent.playbook import ACTIONS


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
            if advice.llm_model != args.model or min(advice.input_tokens, advice.output_tokens) <= 0:
                raise SystemExit(f"{lang}: unexpected model or token counts")
            if (advice.churn_probability, advice.model_version) != (
                expected.churn_probability,
                expected.model_version,
            ):
                raise SystemExit(f"{lang}: /ask differs from /predict")
            if (
                advice.action_id not in advice.retrieved_ids
                or advice.answer != ACTIONS[advice.action_id][lang]
            ):
                raise SystemExit(f"{lang}: unexpected action or language")
            print(
                f"{lang} | {advice.model_version} | {advice.churn_probability} | {advice.action_id} "
                f"| {advice.llm_model} | tokens {advice.input_tokens} in, {advice.output_tokens} out"
            )
            print(advice.answer)


if __name__ == "__main__":
    main()
