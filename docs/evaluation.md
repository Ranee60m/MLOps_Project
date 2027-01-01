# Release checks for the retention assistant

The [workflow](../.github/workflows/evaluate.yml) tests pull requests to `main` and pushes to `main`. The [golden gate](../evaluation/gate.py) runs the real FastAPI route through TestClient. Its two HTTP dependencies are the pinned Project 1 service and Ollama 0.6.8 serving `qwen2.5:3b`. The eight questions differ from those in the [cost experiment](../COST.md).

## Qwen2.5 3B results

The [1 January 2027 main run at `644c5bb`](https://github.com/Ranee60m/MLOps_Project/actions/runs/53150655888/job/164588932521) passed 74 tests. The gate scored 8/8 (4/4 in each language), rejected 5/5, and recorded zero integrity or upstream errors. The [publish job](https://github.com/Ranee60m/MLOps_Project/actions/runs/53150655888/job/164589571825) then built the agent and verified its health before pushing it to GHCR.

### Earlier comparison

On 31 December 2026, the same code at [`f779b43`](https://github.com/Ranee60m/MLOps_Project/commit/f779b43e2efcf42b1843152c704018cf8ca6a060) passed both checks. Project 1 returned `38839de`. The two environments gave different answers on one question.

| Check | [Local CPU report](../reports/gate-qwen-3b.json) | [PR #8 run](https://github.com/Ranee60m/MLOps_Project/actions/runs/53011322896/job/164141739314) |
|---|---:|---:|
| Correct actions | 8/8 | 7/8 |
| Arabic | 4/4 | 4/4 |
| English | 4/4 | 3/4 |
| Rejections | 5/5 | 5/5 |
| Integrity errors | 0 | 0 |
| Upstream failures | 0 | 0 |
| Python tests passed | 74 | 74 |

CI missed English case 4, “How should we investigate intermittent internet outages?” The expected action is `connection`. The chosen action was eligible but incorrect. This puts the CI result exactly at the overall threshold. A fixed seed and temperature zero do not guarantee identical choices across runtimes. Keep this case in the gate. The local report records the successful rerun with the complete Ollama CPU installation. An initial local setup without the optimized CPU libraries timed out before completing a scored case.

## What blocks a release

The required `golden-gate` job waits for `manifests` and fails explicitly if that job fails or is skipped. The [manifest job](https://github.com/Ranee60m/MLOps_Project/actions/runs/53011322896/job/164141605032) checked eight objects from `k8s/` and `argocd/` plus three rendered monitoring resources. Ruff, formatting and pytest run before the live gate. [Configuration tests](../tests/test_model_config.py) compare the Python default, CI and both pod templates.

CI starts Ollama with 2 CPUs, 4 GiB, one loaded model and one request slot. The gate requires at least **7/8 correct, including 3/4 Arabic**, and all five rejections. A dependency failure or integrity error fails the check. The returned action must be eligible, use the exact reviewed wording and preserve the prediction probability and version. The LLM tag must match and both token counts must be positive.

Only a passing push to `main` can publish an image. [Image promotion](deployment.md#release-demo-and-rollback) is a separate reviewed change.

## Reproduce and diagnose

1. Follow the [local setup](../README.md#run-project-2-locally). Start Project 1 on port 8101 and Ollama on 11434. Activate the Project 2 Python environment at the repository root. Use `OLLAMA_MODEL=qwen2.5:3b` or remove any previous override.
2. Run `python -m pytest -q tests/test_guardrails.py tests/test_model_config.py` offline. Run `python -m evaluation.gate` with both services up. A separate agent process is only required for `python -m scripts.smoke`.
3. Inspect `gate-result.json` or download `golden-summary` from the relevant Actions run. Match failed IDs to the one-based order of `CASES` in [gate.py](../evaluation/gate.py). To keep another run, set `GATE_REPORT` to a fresh path.
4. For an upstream failure, check `ollama show qwen2.5:3b` and both health endpoints, then follow the [runbook](runbook.md). A missing model, invalid JSON or unavailable service is a failed run.

Use synthetic data. Filters cover common email, phone and instruction-override patterns. They can miss new wording or reject legitimate strings of digits. Reports omit prompts.

## Historical 1.5B checks

On 23 December 2026, [PR #6](https://github.com/Ranee60m/MLOps_Project/actions/runs/51377851269) and [main at `274260b`](https://github.com/Ranee60m/MLOps_Project/actions/runs/51378802069) used `qwen2.5:1.5b` on Ollama 0.6.8 with predictor `38839de`. Both passed 59 Python tests and validated ten resources. Both scored 7/8 (4/4 Arabic, 3/4 English), missed case 4, rejected 5/5 and reported zero integrity errors and upstream failures. Only the [main job](https://github.com/Ranee60m/MLOps_Project/actions/runs/51378802069/job/158744165939) published `274260b`.
