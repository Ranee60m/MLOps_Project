import json
from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from agent.main import create_app
from agent.telemetry import PROVIDER, REG

EXPORT = InMemorySpanExporter()
PROVIDER.add_span_processor(SimpleSpanProcessor(EXPORT))
BODY = json.loads((Path(__file__).parents[1] / "examples/request-en.json").read_text(encoding="utf-8"))


def test_trace_and_metrics():
    def mock(req):
        if req.url.path == "/predict":
            return httpx.Response(200, json={"model_version": "test", "churn_probability": 0.7})
        return httpx.Response(
            200,
            json={
                "done": True,
                "prompt_eval_count": 12,
                "eval_count": 3,
                "message": {"content": '{"action":"billing"}'},
            },
        )

    EXPORT.clear()
    before = REG.get_sample_value("mos_tokens_total", {"kind": "input"}) or 0
    with TestClient(create_app(transport=httpx.MockTransport(mock))) as client:
        reply = client.post("/ask", json=BODY)
        assert reply.status_code == 200
        metrics = client.get("/metrics").text
    spans = EXPORT.get_finished_spans()
    assert {s.name for s in spans} == {"POST /ask", "tool.predict", "retrieval.playbook", "llm.chat"}
    assert {s.context.trace_id for s in spans} == {int(reply.headers["X-Trace-ID"], 16)}
    assert REG.get_sample_value("mos_tokens_total", {"kind": "input"}) == before + 12
    assert "mos_seconds_bucket" in metrics
    steps = {s.name: s.attributes for s in spans}
    assert steps["tool.predict"]["model.version"] == "test"
    assert "billing" in steps["retrieval.playbook"]["retrieval.action_ids"]
    assert steps["llm.chat"]["gen_ai.usage.input_tokens"] == 12
    assert steps["llm.chat"]["gen_ai.usage.output_tokens"] == 3
    assert BODY["question"] not in metrics + str([s.attributes for s in spans])


def test_isolated_failure_and_rejection():
    EXPORT.clear()
    transport = httpx.MockTransport(lambda req: httpx.Response(503))
    with TestClient(create_app(transport=transport)) as client:
        assert client.post("/ask", json=BODY).status_code == 502
        spans = EXPORT.get_finished_spans()
        assert {s.name for s in spans} == {"POST /ask", "tool.predict"}
        assert all(s.status.is_ok is False for s in spans)
        failed = next(s for s in spans if s.name == "tool.predict")
        assert failed.attributes["error.type"] == "DependencyFailure"
        EXPORT.clear()
        assert client.post("/ask", json={}).status_code == 422
        assert [s.name for s in EXPORT.get_finished_spans()] == ["POST /ask"]
        assert REG.get_sample_value("mos_active") == 0
