# Release checks for the retention assistant

The [workflow](../.github/workflows/evaluate.yml) runs on pull requests to `main` and on pushes to `main`. The [golden gate](../evaluation/gate.py) sends questions to the agent with a real Project 1 predictor and Ollama. The eight questions are independent of the [prompt cost experiment](../COST.md).

## Verified run on 23 December 2026

[Pull request #6](https://github.com/Ranee60m/MLOps_Project/pull/6) tested commit `9e35823`. After the merge, GitHub Actions tested [`274260b`](https://github.com/Ranee60m/MLOps_Project/commit/274260b3ca74e7400266901184b4a3d7b14e2036) on `main`. Both runs used `qwen2.5:1.5b` on Ollama 0.6.8 with Project 1 revision `38839de`.

| Check | [Pull request run](https://github.com/Ranee60m/MLOps_Project/actions/runs/51377851269) | [Main run](https://github.com/Ranee60m/MLOps_Project/actions/runs/51378802069) |
|---|---|---|
| Python tests | 59 passed | 59 passed |
| Correct actions | 7/8 | 7/8 |
| Arabic / English | 4/4 and 3/4 | 4/4 and 3/4 |
| Rejected unsafe or oversized inputs | 5/5 | 5/5 |
| Integrity errors / upstream failures | 0 / 0 | 0 / 0 |
| Kubernetes and Argo CD resources | 10 valid | 10 valid |
| Image publication | Skipped by design | [Published `274260b` to GHCR](https://github.com/Ranee60m/MLOps_Project/actions/runs/51378802069/job/158744165939) |

**Case 4 was the only miss in both runs.** The English question about intermittent internet outages expects `connection`. The answer passed the integrity checks but the selected action was incorrect. The gate passed at its minimum overall threshold. The 16/16 result in the cost report measures a different set of prompts.

## What blocks a release

The required `golden-gate` job waits for `manifests`. If validation fails or is skipped, the gate fails explicitly before starting the model. A successful manifest check lets the gate run Ruff lint and formatting checks, the Python tests and the live evaluation.

The team requires at least 7/8 correct actions, including 3/4 Arabic, and all five rejections. Any upstream failure or integrity error fails the gate. Each answer must use an eligible action, match the reviewed wording in the requested language and preserve the probability and model version returned by Project 1.

The [manifest job](https://github.com/Ranee60m/MLOps_Project/actions/runs/51378802069/job/158742806181) validated seven resources from `k8s/` and `argocd/` plus three rendered monitoring resources. Only a push to `main` that passes both jobs can publish an image. [Promoting the image to minikube](deployment.md#release-demo-and-rollback) is a separate step.

## Reproduce and diagnose

1. Follow the [local setup](../README.md#run-project-2-locally) for Project 1 on port 8101 and Ollama on port 11434. Use the Project 2 Python environment at the repository root.
2. Run `python -m pytest -q tests/test_guardrails.py` to exercise the input filters and regression thresholds offline. Then run `python -m evaluation.gate` to test the agent against both services.
3. Review `gate-result.json` locally or download the `golden-summary` artifact from the run. Match any failed ID to the one-based order of `CASES` in [gate.py](../evaluation/gate.py). The [main job log](https://github.com/Ranee60m/MLOps_Project/actions/runs/51378802069/job/158742806790) also contains the report.

Use synthetic data. The filters cover common email, phone and instruction-override patterns. They can miss new wording or reject legitimate strings of digits. The summary omits raw prompts.
