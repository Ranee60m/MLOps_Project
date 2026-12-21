# How a churn question becomes a recommendation

The solid lines show the request path implemented in this repository. The dashed lines show the team's release and monitoring plan. The latter requires the three integration branches described in the [README](../README.md).

```mermaid
flowchart LR
    client["Client · Arabic or English"] -->|POST /ask| api["FastAPI validation"]
    api -->|Validated request| agent["Retention agent"]
    agent -->|Five customer fields| churn["Project 1 · POST /predict"]
    churn -->|Probability and version| agent
    agent -->|Product, contacts, score| kb["Bilingual playbook"]
    kb -->|Eligible actions| agent
    agent -->|Question, score, topic labels| llm["Ollama · POST /api/chat"]
    llm -->|One action ID| agent
    agent -->|Validate and render| answer["Score, source, answer, tokens"]
    answer --> client
    guards["PII and injection checks"] -.-> api
    agent -.-> traces["Tool, retrieval and LLM spans"]
    agent -.-> metrics["Prometheus metrics"]
    traces -.-> graf["Grafana and SLO alert"]
    metrics -.-> graf
    pr["Pull request"] -.-> ci["Golden gate and tests"]
    ci -.-> image["GHCR image on main"]
    image -.-> manifest["Reviewed image tag in Git"]
    manifest -.-> argo["Argo CD"]
    argo -.-> cluster["minikube · mos"]
    cluster -.-> api
    cluster -.-> llm
```

## Follow the Arabic example

1. [The client](../examples/request-ar.json) asks how to follow up on three support calls. [Validation](../agent/contracts.py) checks the language, length, customer types and ranges. Extra fields are rejected. A rejected request produces a generic 422 and bypasses both services.
2. [The agent](../agent/pipeline.py) sends only the five customer fields to the original model. The pinned local training run returned a churn probability of **0.827** and version **38839de**. Different deployments can return a different score or version.
3. [Retrieval](../agent/playbook.py) starts with billing and contract options. A previous call makes the support action available. An internet subscription makes connection checks available. A score of at least 0.5 adds a follow-up option, while a lower score adds a routine check. This threshold is a routing rule for the demo.
4. The agent gives Ollama the question, score and eligible topics. The JSON schema restricts the choice to one of those IDs. The server checks membership again, looks up the reviewed Arabic wording and returns it alongside the original probability and version. No contract change or ticket is issued.
5. The client receives the eligible IDs, chosen ID, LLM tag and token counts. The [live smoke test](../scripts/smoke.py) checks the probability and version against a separate direct prediction and verifies the wording.

## Why separate prediction from language?

Only Project 1 estimates churn. The LLM chooses how to respond to the question within the eligible playbook. The result is easy to audit and translate. The trade-off is limited coverage. A question outside the playbook can still receive a weak suggestion, so a human should review any action.

## Failure isolation

| Observation | Check first | What happens |
|---|---|---|
| 422 | JSON keys, field ranges and question length | No upstream calls |
| 502 with `predict failed` | Project 1 service, HTTP status and response schema | No LLM call |
| 502 with `ollama failed` | Installed tag, JSON schema support, token counts and selected ID | No fabricated answer |
| 504 | Service named in the error and available CPU | Caller sees a timeout |

The HTTP client uses a 5-second timeout for the prediction request and a 90-second read timeout for Ollama. No automatic retry is made. A retry can double inference cost. The agent is stateless, and its local health endpoint remains available during dependency failures.
