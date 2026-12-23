# Operating the agent on minikube

Ollama serves a quantized model on CPU and supports constrained JSON output, so inference stays on the demo machine. The selected model is `qwen2.5:1.5b` ([MODEL_SELECTION.md](../MODEL_SELECTION.md)). It loaded in about 1.2 GB on the test laptop, well under the 4 GiB Ollama limit. If the pod is killed for running out of memory, raise the limit or choose a smaller measured candidate. The first model pull needs disk space on the 10 GiB PVC and a few minutes.

| Component | Image | Requests and limits | Why |
|---|---|---|---|
| `ollama` | `ollama/ollama:0.6.8` | 500m / 1Gi, limit 2 CPU / 4Gi | Two CPUs matches the cost measurement in [COST.md](../COST.md). 4 GiB leaves headroom over the 1.2 GB model. A single loaded model and a single parallel request keep memory predictable. |
| `mos-agent` | `ghcr.io/ranee60m/mlops_project:f3416ee` | 100m / 128Mi, limit 1 CPU / 512Mi | Stateless HTTP service. Most of the time per request is spent waiting on Ollama. |

The Ollama pod becomes **ready** only once `ollama show` finds the model. Process liveness uses `/api/version`. The agent's probes use `/health`, which only covers process availability. It does not check Project 1 or Ollama.

## Deploy

1. Check the minikube context, Argo CD in `argocd`, a default storage class, and a healthy Project 1 `churn-api` service in `default`. Check that the cluster can pull the GHCR tag. Keep registry credentials out of Git.
2. Once the reviewed manifests are on `main`, run `kubectl --context minikube apply -f argocd/application.yaml`. Check the application status, revision and pod events. This application only manages `k8s/`. Install the monitoring overlay in `observability/` separately.
3. Forward the agent service in `mos` to port 8102 and the predictor in `default` to port 8101. Run `python -m scripts.smoke --agent-url http://127.0.0.1:8102 --predict-url http://127.0.0.1:8101/predict` in the Project 2 environment.

## Release and rollback

To release, pick an image from a successful `main` build of the *Evaluate and release* workflow. Change the image tag in `k8s/agent.yaml` in a reviewed pull request, merge it, and watch Argo CD sync. Check the live tag, the Argo CD revision and the smoke result. To roll back, revert the promotion commit on a new branch and merge the reviewed revert. Do not edit the running Deployment, because Argo CD's self-heal will undo the change.

## Verification record

**TODO:** After deployment, fill in the cluster resources, the tested image tag, the observed Argo CD revision and the smoke result. Until then:

- Manifests: not yet validated with `kubectl --dry-run=server`. Docker Desktop and minikube were not running.
- Image `ghcr.io/ranee60m/mlops_project:f3416ee`: `docker manifest inspect` succeeded on 23 December 2026.
