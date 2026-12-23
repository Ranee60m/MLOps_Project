"""One registry per process, one trace per POST /ask. Only bounded labels."""

import os
from contextlib import contextmanager
from time import perf_counter

from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import StatusCode
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram

REG = CollectorRegistry()
REQUESTS = Counter("mos_requests", "Completed /ask calls", ["result"], registry=REG)
LATENCY = Histogram(
    "mos_seconds",
    "Seconds per /ask call",
    registry=REG,
    buckets=(0.1, 0.5, 1, 2, 5, 10, 20, 45, 90, 120),
)
ACTIVE = Gauge("mos_active", "In-flight calls", registry=REG)
TOKENS = Counter("mos_tokens", "Ollama tokens", ["kind"], registry=REG)
SCORES = Counter("mos_scores", "Predictions by risk band", ["band"], registry=REG)
for label in ("success", "rejected", "error"):
    REQUESTS.labels(label)
for label in ("high", "low"):
    SCORES.labels(label)

PROVIDER = TracerProvider(resource=Resource.create({"service.name": "mos-agent"}))
endpoint = os.getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")
if endpoint:
    PROVIDER.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint, timeout=3)))
TRACER = PROVIDER.get_tracer("mos-agent")


@contextmanager
def trace_step(name):
    with TRACER.start_as_current_span(
        name, record_exception=False, set_status_on_exception=False
    ) as span:
        try:
            yield span
        except Exception as exc:
            # The class name only. Exception text can carry upstream details.
            span.set_attribute("error.type", type(exc).__name__)
            span.set_status(StatusCode.ERROR)
            raise


async def observe(request, call_next):
    if request.method != "POST" or request.url.path != "/ask":
        return await call_next(request)
    started = perf_counter()
    outcome = "error"
    with ACTIVE.track_inprogress(), trace_step("POST /ask") as span:
        trace_id = format(span.get_span_context().trace_id, "032x")
        request.state.trace_id = trace_id  # Read by the handler for unexpected errors.
        try:
            response = await call_next(request)
            status = response.status_code
            span.set_attribute("http.response.status_code", status)
            if status >= 500:
                span.set_status(StatusCode.ERROR)
            else:
                outcome = "rejected" if status >= 400 else "success"
            response.headers["X-Trace-ID"] = trace_id
            return response
        finally:
            REQUESTS.labels(outcome).inc()
            LATENCY.observe(perf_counter() - started)


def record_score(probability):
    SCORES.labels("high" if probability >= 0.5 else "low").inc()


def record_usage(generation):
    TOKENS.labels("input").inc(generation.prompt_eval_count)
    TOKENS.labels("output").inc(generation.eval_count)
