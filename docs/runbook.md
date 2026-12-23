# Monitoring the assistant

Every `POST /ask` produces one trace and updates one set of Prometheus metrics. The response header `X-Trace-ID` links a single answer to its trace. Questions and customer fields never appear in spans or metric labels.

| Signal | Source | Where to look |
|---|---|---|
| Traces | OpenTelemetry spans `POST /ask`, `tool.predict`, `retrieval.playbook`, `llm.chat` | Jaeger, port 16686 |
| Metrics | `GET /metrics` on the agent | Prometheus, port 9090 |
| Dashboard | [dashboard.json](../observability/dashboard.json), uid `mos-ops` | Grafana, port 3000 |
| Alerts | [rules.yml](../observability/rules.yml) | Prometheus, Alerts page |

## Run it

**On a laptop.** [compose.yaml](../observability/compose.yaml) starts the three tools with the same configuration files as the cluster. Start Project 1 on 8101 and Ollama as described in the [README](../README.md), then run the agent on port 8000.

```powershell
docker compose -f observability/compose.yaml up -d
$env:OTEL_EXPORTER_OTLP_TRACES_ENDPOINT = "http://127.0.0.1:4318/v1/traces"
python -m uvicorn agent.main:app --host 127.0.0.1 --port 8000
```

Docker Desktop lets the containers reach an agent bound to 127.0.0.1. With Docker Engine on Linux, bind the agent to an address the containers can reach, such as the Docker bridge IP.

In a second terminal, send traffic and open <http://127.0.0.1:3000/d/mos-ops>.

```powershell
python -m scripts.traffic --low 5 --high 5
```

**On minikube.** Run `kubectl apply -k observability` once namespace `mos` exists. Prometheus scrapes the service `mos-agent` on port 8000. The agent Deployment needs `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` set to `http://mos-monitor.mos.svc.cluster.local:4318/v1/traces`. Without it the agent works but exports no traces.

This is a lab setup. Storage is temporary and Grafana allows anonymous viewers, so keep the ports private.

## Read the panels

| Panel | Meaning |
|---|---|
| Request rate, server errors, p95 latency, in flight | The four golden signals: traffic, errors, latency, saturation |
| Tokens per second | Input and output token counts reported by Ollama |
| High-risk share | Drift proxy. Absolute change in the share of scores of at least 0.5 against the previous 30 minutes |
| Success over 30m | The SLO indicator |
| Firing alerts | Number of active alerts |

Drift stays blank until both 30-minute windows hold at least 20 scores. It shows that predictions changed. It does not show that they became wrong, because we have no true churn labels.

## Availability SLO

**99% of eligible `/ask` calls succeed over a rolling 30 minutes.** Eligible calls are successes plus server errors. Rejected input (422) is excluded because the service behaved correctly.

- `MosAvailabilityLow` fires after one minute below target with at least 20 eligible calls. The minimum stops one failure in a quiet period from raising an alert.
- `MosScrapeDown` fires when Prometheus cannot reach the agent for one minute. Without it, a dead agent would look like silence.

Test the rules, including the low-traffic and drift cases:

```sh
cd observability
promtool test rules rules-test.yml
```

## Diagnose a fault

1. Open the dashboard. Check whether errors, latency or both changed, and when.
2. Copy the `X-Trace-ID` of a failed response into the Jaeger search box.
3. Find the span marked as an error.

| Failed span | Likely cause | Next step |
|---|---|---|
| `tool.predict` | Project 1 is down, slow or returned an unexpected body | Call its `/health`, then check `PREDICT_URL` |
| `llm.chat` | Ollama is down, the model tag is missing or the output was unusable | Run `ollama list`, then check `OLLAMA_URL` and `OLLAMA_MODEL` |
| None, status 422 | The input was rejected | No action on the service |

4. Fix the dependency, send a request and check that all three child spans are back.

## Rehearsal on 23 December 2026

Run on one Windows laptop with compose, `qwen2.5:1.5b` and a local Project 1 model (`3ce64f6`). It was not run on minikube.

| Step | Observed |
|---|---|
| 7 healthy requests | All 200, four spans each in the trace we opened |
| Stop Project 1, send 24 requests | All 502. The trace held only `POST /ask` and `tool.predict`, both marked as errors, so retrieval and the LLM never ran |
| Availability | Fell from 100% to about 23% |
| `MosAvailabilityLow` | Pending, then firing about 80 seconds after the last failed request |
| Restart Project 1, send 4 requests | All 200 with all three child spans |

The alert stays active after recovery because the failures remain in the 30-minute window. Recovery shows first in new traces and in the error rate.
