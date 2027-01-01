import json
from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from agent.main import create_app
from agent.pipeline import Settings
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
                "model": json.loads(req.content)["model"],
                "done": True,
                "prompt_eval_count": 12,
                "eval_count": 3,
                "message": {"content": '{"action":"billing"}'},
            },
        )

    EXPORT.clear()
    before = REG.get_sample_value("mos_tokens_total", {"kind": "input"}) or 0
    observed = REG.get_sample_value("mos_seconds_count")
    with TestClient(create_app(transport=httpx.MockTransport(mock))) as client:
        reply = client.post("/ask", json=BODY)
        assert reply.status_code == 200
        metrics = client.get("/metrics").text
    spans = EXPORT.get_finished_spans()
    assert {s.name for s in spans} == {"POST /ask", "tool.predict", "retrieval.playbook", "llm.chat"}
    assert {s.context.trace_id for s in spans} == {int(reply.headers["X-Trace-ID"], 16)}
    assert REG.get_sample_value("mos_tokens_total", {"kind": "input"}) == before + 12
    assert "mos_seconds_bucket" in metrics
    assert REG.get_sample_value("mos_seconds_count") == observed + 1
    steps = {s.name: s.attributes for s in spans}
    assert steps["tool.predict"]["model.version"] == "test"
    assert "billing" in steps["retrieval.playbook"]["retrieval.action_ids"]
    assert steps["llm.chat"]["gen_ai.request.model"] == Settings.from_env().model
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
        assert all(s.status.status_code is StatusCode.ERROR for s in spans)
        failed = next(s for s in spans if s.name == "tool.predict")
        assert failed.attributes["error.type"] == "DependencyFailure"
        EXPORT.clear()
        assert client.post("/ask", json={}).status_code == 422
        assert [s.name for s in EXPORT.get_finished_spans()] == ["POST /ask"]
        assert REG.get_sample_value("mos_active") == 0


def test_score_counts_when_llm_fails():
    def mock(req):
        if req.url.path == "/predict":
            return httpx.Response(200, json={"model_version": "test", "churn_probability": 0.7})
        return httpx.Response(503)

    high = REG.get_sample_value("mos_scores_total", {"band": "high"})
    with TestClient(create_app(transport=httpx.MockTransport(mock))) as client:
        assert client.post("/ask", json=BODY).status_code == 502
    assert REG.get_sample_value("mos_scores_total", {"band": "high"}) == high + 1


def test_unexpected_error_keeps_trace_id():
    def broken(req):
        raise RuntimeError("private upstream details")

    EXPORT.clear()
    app = create_app(transport=httpx.MockTransport(broken))
    with TestClient(app, raise_server_exceptions=False) as client:
        reply = client.post("/ask", json=BODY)
    assert reply.status_code == 500
    assert reply.json() == {"detail": "Internal error"}
    assert {s.context.trace_id for s in EXPORT.get_finished_spans()} == {
        int(reply.headers["X-Trace-ID"], 16)
    }


def test_shutdown_exports_buffered_spans():
    buffered = InMemorySpanExporter()
    PROVIDER.add_span_processor(BatchSpanProcessor(buffered, schedule_delay_millis=60_000))
    with TestClient(create_app()) as client:
        client.post("/ask", json={})
        assert not buffered.get_finished_spans()
    assert [s.name for s in buffered.get_finished_spans()] == ["POST /ask"]
