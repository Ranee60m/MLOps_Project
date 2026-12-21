# MLOPS Project

AI381 · Machine Learning Operations · Group 35

## Project 1

[**Customer churn prediction service · Mohammad Al-Omari’s repository**](https://github.com/mohammadomari2005-dev/MLOps-project-1)

Project 1 estimates the probability that a customer will leave. A FastAPI service exposes prediction, health and Prometheus endpoints. The team tracked training runs in MLflow, compared candidate models, and used a promotion gate before packaging the selected model. GitHub Actions builds the service image and Argo CD deploys it to minikube.

Project 2 calls that service over HTTP. Training and model artifacts stay in the original repository. See the [prediction contract](https://github.com/mohammadomari2005-dev/MLOps-project-1/blob/38839de9cbc689427cbc35e581d7e10a1bbbf435/src/app/main.py) and [Project 1 architecture](https://github.com/mohammadomari2005-dev/MLOps-project-1/blob/38839de9cbc689427cbc35e581d7e10a1bbbf435/docs/architecture.md).

## Project 2

**LLM and Agent Extension, Operated** · A bilingual customer retention assistant

A support agent asks, “The customer has called three times. What should we do next?” The assistant gets a churn score from Project 1, retrieves eligible actions and asks a local language model to select one. It returns the original probability, the model version and a suggested response in Arabic or English. The assistant cannot change an account, place a call or issue a discount.

[Architecture and request flow](docs/architecture.md) · [Run locally](#run-project-2-locally) · [API](#api) · [Cost measurements](COST.md) · [Team work](#team-work)

### Current scope

The API, bilingual playbook, Project 1 integration, Ollama client, Docker image definition, tests and paired cost experiment run locally. The deployment, independent evaluation gate, expanded guardrails, monitoring and final model comparison are assigned below. Use synthetic data during development. The current input checks cover structure, types, lengths and ranges. PII and prompt-injection filtering are pending.

### How a request works

1. [FastAPI](agent/main.py) validates the language, question and five customer fields. Invalid requests stop before either network call.
2. [The prediction tool](agent/pipeline.py) posts only those five fields to Project 1. A failed tool call stops the request.
3. [The playbook](agent/playbook.py) filters actions by service type, previous contacts and predicted risk. Ollama sees the question, score and short labels for the available actions.
4. Ollama returns one action ID using a constrained JSON response. The server checks that ID against the retrieved set and renders the approved text in the requested language. The probability and model version come directly from Project 1.

Ollama supports local CPU inference, quantized models and schema-constrained output. This makes it practical to test on a laptop without sending prompts to a hosted LLM. We tested `qwen2.5:1.5b` locally. The final cluster model should follow the Lab 6 hardware check and the team's two-model comparison.

### Run Project 2 locally

Use Git, Python 3.12 and [Ollama](https://ollama.com/download). The commands below use Windows PowerShell from the same parent folder in each terminal. On Linux or macOS, use `source .venv/bin/activate` to activate each environment, `export NAME=value` for environment variables and `curl` in place of `curl.exe`.

**Terminal 1 · Start Project 1**

For a repeatable local test, train the original baseline in its own environment. If the team already serves Project 1, skip this terminal and set `PREDICT_URL` to its full prediction endpoint in the agent and smoke-test terminals.

```powershell
git clone https://github.com/mohammadomari2005-dev/MLOps-project-1.git
cd MLOps-project-1
git switch --detach 38839de9cbc689427cbc35e581d7e10a1bbbf435
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:GIT_SHA = git rev-parse HEAD
python -m src.train.train
python -m uvicorn src.app.main:app --host 127.0.0.1 --port 8101
```

**Terminal 2 · Prepare Ollama**

Start the Ollama desktop app or run `ollama serve` in a separate terminal if it is not already running. Pull a model that supports structured output.

```powershell
ollama pull qwen2.5:1.5b
ollama list
```

**Terminal 3 · Start this repository**

```powershell
git clone https://github.com/Ranee60m/MLOps_Project.git
cd MLOps_Project
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m uvicorn agent.main:app --host 127.0.0.1 --port 8102
```

**Terminal 4 · Check both languages**

```powershell
cd MLOps_Project
.\.venv\Scripts\Activate.ps1
curl.exe -fsS http://127.0.0.1:8102/health
curl.exe -fsS http://127.0.0.1:8102/ask -H "Content-Type: application/json" --data-binary "@examples/request-ar.json"
curl.exe -fsS http://127.0.0.1:8102/ask -H "Content-Type: application/json" --data-binary "@examples/request-en.json"
python -m scripts.smoke
```

The [smoke test](scripts/smoke.py) calls both live services. It compares the score and version with a separate call to Project 1 and verifies that each answer comes from an eligible action in the requested language. Open [interactive API docs](http://127.0.0.1:8102/docs) while the agent is running.

### API

| Endpoint | Behavior |
|---|---|
| `GET /health` | Local liveness and configured LLM tag. Does not contact dependencies. |
| `POST /ask` | Return a recommendation with the original churn score, action IDs, model identifiers and token counts. |

Use [the Arabic request](examples/request-ar.json) or [the English request](examples/request-en.json). The top-level keys are `language` (`ar` or `en`), `question` (1–300 characters, nonblank) and `customer`. All fields are required. Extra keys are rejected.

| Customer field | Accepted input |
|---|---|
| `tenure_months` | Integer from 0 to 120 |
| `monthly_charges` | Number above 0 and at most 1,000 |
| `contract` | `month-to-month`, `one-year`, `two-year` |
| `internet_service` | `dsl`, `fiber`, `none` |
| `support_calls` | Integer from 0 to 50 |

One observed Arabic response from the pinned baseline and the local Qwen model follows. Token counts and predictions can change with model revisions.

```json
{
  "churn_probability": 0.827,
  "model_version": "38839de",
  "answer": "راجِع طلبات الدعم الأخيرة مع العميل واسأله عن المشكلات التي ما زالت دون حل.",
  "action_id": "support",
  "retrieved_ids": ["billing", "contract", "support", "connection", "follow_up"],
  "llm_model": "qwen2.5:1.5b",
  "input_tokens": 146,
  "output_tokens": 6
}
```

A `422` indicates invalid input. A `502` means a dependency failed or returned an unusable response. A `504` indicates a timeout. Error bodies identify the failed service without echoing the question or upstream response.

### Configuration and Docker

Set variables before starting the API. In PowerShell, for example, use `$env:OLLAMA_MODEL = "qwen2.5:1.5b"`.

| Variable | Local default | Planned minikube value |
|---|---|---|
| `PREDICT_URL` | `http://127.0.0.1:8101/predict` | `http://churn-api.default.svc.cluster.local/predict` |
| `OLLAMA_URL` | `http://127.0.0.1:11434` | `http://ollama.mos.svc.cluster.local:11434` |
| `OLLAMA_MODEL` | `qwen2.5:1.5b` | Tag confirmed by Lab 6 and model comparison |

The [Dockerfile](Dockerfile) runs as UID 10001 and exposes port 8000. To check the image independently, stop any agent already bound to 8102 or use a different host port.

```sh
docker build -t mos-agent:local .
docker run --rm -p 127.0.0.1:8102:8000 mos-agent:local
```

This command supports a liveness check. For `/ask`, pass both service URLs with `-e` and use addresses reachable from the container. Its loopback address points to the container itself. If the build environment uses a private TLS certificate authority, BuildKit can mount a trusted bundle with `--secret id=ca_bundle,src=/path/to/ca-bundle.crt`.

### Tests and cost experiment

Run these checks in the Project 2 environment. The tests simulate the external services, so they work offline.

```sh
python -m ruff check .
python -m ruff format --check .
python -m pytest -q
```

With both dependencies running, reproduce the paired measurement using a separate output file.

```sh
python -m scripts.benchmark --model qwen2.5:1.5b --hourly-usd 0.10 --repeats 2 --out reports/local-run.json
```

In the final tuning run, short labels reduced mean input tokens from 198.25 to 128 and mean elapsed time from 4.09 to 2.11 seconds. Both variants chose the expected action in all 16 trials. [COST.md](COST.md) explains the earlier Arabic failure, the sample size, measured latency and assumed machine price. Independent release evaluation is a separate work item.

### Team work

Each member owns approximately one quarter of the engineering effort. The split covers implementation, verification, documentation and a live demonstration. The table describes ownership, not a record of completed commits.

| Owner | Branch | Deliverables |
|---|---|---|
| Raneem | `main` | Agent, Project 1 tool, retrieval, Ollama integration, API tests, Dockerfile, architecture and measured cost experiment |
| Mohammad | `feat/mohammad-serving-gitops` | Lab 6 model check, Ollama and agent on minikube, Argo CD, deployment guide and two-model selection memo |
| Hadeel | `feat/hadeel-evaluation-guardrails` | PII and injection filters, input limits, bilingual golden set, regression gate in CI and image publication after success |
| Ali | `feat/ali-observability-slo` | Tool, retrieval and LLM traces, Prometheus metrics, Grafana dashboard, drift indicator, SLO alert and incident runbook |

Create each team branch from the latest `origin/main` under the contributor's own GitHub account. Open a pull request with the commands run, observed results and remaining assumptions. Review changes before merging to `main`. Keep private data, credentials and local environments out of Git.

### Integration and ten-minute demo plan

1. **Minutes 0–2** · Raneem sends an Arabic request, checks the original score and explains the cost trade-off.
2. **Minutes 2–4** · Hadeel shows a rejected unsafe request and a PR passing the golden-set gate, alongside evidence that a worse change fails.
3. **Minutes 4–6** · Mohammad promotes a tested GHCR image tag through a reviewed manifest change and verifies the Argo CD sync in minikube.
4. **Minutes 6–8** · Ali reproduces an isolated dependency failure, locates the failing span on the dashboard and verifies recovery.
5. **Minutes 8–10** · The team answers questions. Each member can follow one request across the [architecture diagram](docs/architecture.md).

Before submission, verify the merged state on `main`, the two-model memo, the dashboards and alert, and a fresh end-to-end run from the repository. The release and monitoring steps above describe the integration target until their branches are merged.
