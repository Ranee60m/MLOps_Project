# How a churn question becomes a recommendation

FastAPI checks the request before calling either service. The agent then uses Project 1 to estimate churn and Ollama to select an eligible action. OpenTelemetry records each step the request reaches.

```mermaid
flowchart TD
    client["Client · Arabic or English"] -->|POST /ask| api["FastAPI validation and guardrails"]
    api -->|Rejected| reject["422 · No upstream calls"]
    api -->|Accepted| agent["Retention agent"]
    agent -->|Five customer fields| churn["Project 1 · POST /predict"]
    churn -->|Probability and version| agent
    agent -->|Product, contacts, score| kb["Bilingual playbook"]
    kb -->|Eligible actions| agent
    agent -->|Question, score, topic labels| llm["Ollama · qwen2.5:3b · POST /api/chat"]
    llm -->|One action ID| agent
    agent -->|Validate and render| answer["Score, source, answer, tokens"]
    answer -->|X-Trace-ID| client
```

## Follow the Arabic example

1. [The client](../examples/request-ar.json) asks how to follow up on three support calls. [Validation](../agent/contracts.py) checks the language, length, customer types and ranges. [Guardrails](../agent/guardrails.py) screen the question for email addresses, phone numbers and attempts to override instructions. A rejected request produces a generic 422 and bypasses both services.
2. [The agent](../agent/pipeline.py) sends only the five customer fields to the original model. The pinned local training run returned a churn probability of **0.827** and version **38839de**. Different deployments can return a different score or version.
3. [Retrieval](../agent/playbook.py) starts with billing and contract options. A previous call makes the support action available. An internet subscription makes connection checks available. A score of at least 0.5 adds a follow-up option, while a lower score adds a routine check. This threshold is a routing rule for the demo.
4. The agent gives Ollama the question, score and eligible topics. The JSON schema restricts the choice to one of those IDs. The server verifies that Ollama returned the requested model tag, checks membership again, looks up the reviewed Arabic wording and returns it alongside the original probability and version. No contract change or ticket is issued.
5. The client receives the eligible IDs, chosen ID, LLM tag and token counts. The [live smoke test](../scripts/smoke.py) compares the probability and version with a separate direct prediction and checks the selected model, positive token counts and wording. The local 3B run selected `support` with 146 input and 7 output tokens.

## Monitoring and release checks

```mermaid
flowchart TD
    api["POST /ask"] --> spans["OpenTelemetry spans"]
    spans -->|OTLP enabled| jaeger["Jaeger"]
    api --> metrics["Request and model metrics"]
    metrics -->|GET /metrics| prom["Prometheus"]
    prom --> graf["Grafana dashboard"]
    prom --> alerts["Availability and scrape alerts"]
    pr["Pull request to main"] --> gate["Manifest validation, tests and 3B golden gate"]
    push["Push to main"] --> gate
    gate -->|Success on main| image["Publish image to GHCR"]
    image -->|Reviewed PR| tag["Image tag in k8s/agent.yaml"]
    tag --> argo["Argo CD"]
    model["Shared model tag in k8s/ollama.yaml on main"] --> argo
    argo --> cluster["Agent and Ollama on minikube · mos"]
    argo --> monitor["Prometheus, Jaeger, Grafana · mos"]
```

Use the response’s `X-Trace-ID` to find the request in Jaeger when export is configured. A successful request has three child spans named `tool.predict`, `retrieval.playbook` and `llm.chat`. The [monitoring runbook](runbook.md) covers trace export, the Grafana dashboard and the 99% availability target over 30 minutes.

The [immutable ConfigMap](../k8s/ollama.yaml) supplies the same tag to the Ollama download and readiness checks and to the [agent](../k8s/agent.yaml). A change to those manifests on `main` can reach the cluster before a new image is published. The agent reads `OLLAMA_MODEL` at startup. Its `/health` endpoint shows configuration, while a successful `/ask` on the new image confirms that Ollama reported the same tag.

The [release gate](evaluation.md) evaluates four Arabic and four English questions. It also checks that the API rejects five unsafe or oversized inputs. Only a passing push to `main` can publish an image. A reviewed pull request then changes the image tag in `k8s/`, and Argo CD applies it to minikube. The [deployment guide](deployment.md) describes the three Argo CD applications, resource limits and rollback.

## Why separate prediction from language?

Only Project 1 estimates churn. The LLM chooses how to respond to the question within the eligible playbook. The result is easy to audit and translate. The trade-off is limited coverage. A question outside the playbook can still receive a weak suggestion, so a human should review any action.

## Failure isolation

| Observation | Check first | What happens |
|---|---|---|
| 422 | JSON keys, field ranges, question length and guardrail checks | No upstream calls |
| 502 with `predict failed` | Project 1 service, HTTP status and response schema | No LLM call |
| 502 with `ollama failed` | Installed and returned tags, JSON schema support, token counts and selected ID | No fabricated answer |
| 504 | Service named in the error and available CPU | Caller sees a timeout |

The HTTP client uses a 5-second timeout for the prediction request and a 90-second read timeout for Ollama. No automatic retry is made. A retry can double inference cost. The agent is stateless, and its local health endpoint remains available during dependency failures.
