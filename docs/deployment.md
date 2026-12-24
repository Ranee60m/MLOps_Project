# Operating the agent on minikube

Argo CD deploys three applications to one minikube cluster. Project 1 stays in its own repository. This repository holds the agent, the LLM server and the monitoring stack.

| Argo CD application | Source | Namespace | What it runs |
|---|---|---|---|
| `churn-api` | [Project 1](https://github.com/mohammadomari2005-dev/MLOps-project-1) `k8s/` on `main` | `default` | The churn model behind `POST /predict` |
| `mos-assistant` ([application.yaml](../argocd/application.yaml)) | `k8s/` on `main` | `mos` | `mos-agent` and `ollama` |
| `mos-monitoring` ([monitoring.yaml](../argocd/monitoring.yaml)) | `observability/` on `main` | `mos` | Prometheus, Jaeger and Grafana in `mos-monitor` |

Ollama serves `qwen2.5:1.5b` ([MODEL_SELECTION.md](../MODEL_SELECTION.md)) quantized on CPU, with constrained JSON output, so prompts never leave the cluster. The model is stored on the `ollama-cache` PVC, so a restarted pod does not download it again.

| Component | Image | Requests and limits | Why |
|---|---|---|---|
| `ollama` | `ollama/ollama:0.6.8` | 500m / 1Gi, limit 2 CPU / 4Gi | Two CPUs matches the cost measurement in [COST.md](../COST.md). The pod used 1.6 GiB at peak, so 4 GiB leaves headroom. One loaded model and one parallel request keep memory predictable. |
| `mos-agent` | `ghcr.io/ranee60m/mlops_project:f3416ee` | 100m / 128Mi, limit 1 CPU / 512Mi | Stateless HTTP service. It used about 55 MiB and mostly waits on Ollama. |

The probes check different things:
- **Ollama readiness** runs `ollama show "$MODEL_TAG"`. The pod only receives traffic once the model is installed.
- **Ollama liveness** uses `/api/version`, which only shows the server process is up.
- **Agent probes** use `/health`. It does not contact Project 1 or Ollama, so a dependency failure shows up as a 502 or 504 on `/ask`, not as a restart loop.

## Deploy

1. Start minikube and check that Argo CD is running in `argocd` and that a default storage class exists.
2. If `churn-api` is not deployed yet, apply Project 1's `argocd/application.yaml`.
3. Run `kubectl --context minikube apply -f argocd/application.yaml -f argocd/monitoring.yaml`.
4. Wait for `kubectl --context minikube -n argocd get applications` to show all three as `Synced` and `Healthy`. The first start downloads a 1.75 GB Ollama image and the 986 MB model, which can take more than 10 minutes.
5. In separate terminals, run `kubectl -n default port-forward svc/churn-api 8101:80` and `kubectl -n mos port-forward svc/mos-agent 8102:8000`.
6. Run `python -m scripts.smoke --agent-url http://127.0.0.1:8102 --predict-url http://127.0.0.1:8101/predict`.
7. For the dashboards, run `kubectl -n mos port-forward svc/mos-monitor 3000:3000 9090:9090 16686:16686`. Grafana is at <http://127.0.0.1:3000/d/mos-ops> and Jaeger at <http://127.0.0.1:16686>. The [runbook](runbook.md) covers the rest.

## Verify the live applications after a merge

From the Project 2 repository root on the laptop running minikube, use Python 3.12 with Git and kubectl on the path.

```sh
python -m scripts.check_deployment
```

This [read-only check](../scripts/check_deployment.py) reads the three Applications in the `argocd` namespace using the `minikube` context. It checks each source repository, directory, destination namespace and branch. A passing result requires `main`, `Synced`, `Healthy` and the current Git commit for each repository. The Git revision and the deployed Docker image tag can differ because the image is promoted separately.

Keep the timestamp and three output lines as evidence. A nonzero exit means a mismatch or an unavailable service. If Argo CD is still reconciling, wait for its next refresh and run the check again. If a row shows a feature branch, check the live Application's target revision against the manifest in Git. Run the bilingual smoke test in step 6 to verify the application responses.

## Release, demo and rollback

Every merge to `main` that passes the *Evaluate and release* workflow publishes `ghcr.io/ranee60m/mlops_project:<first 7 characters of the SHA>`. To promote one:

1. Create a branch and change the image tag in [k8s/agent.yaml](../k8s/agent.yaml) to the published tag.
2. Open a pull request. CI validates the manifests, then runs lint, formatting, tests and the bilingual evaluation.
3. Merge it once `manifests` and `golden-gate` both pass. Argo CD polls the repository about every 3 minutes. Click *Refresh* in the Argo CD UI, or run `kubectl -n argocd annotate application mos-assistant argocd.argoproj.io/refresh=normal --overwrite`, to sync now.
4. Check the live tag with `kubectl -n mos get deploy mos-agent -o jsonpath='{.spec.template.spec.containers[0].image}'` and run the smoke test again.

The `manifests` job in the [workflow](../.github/workflows/evaluate.yml) runs [kubeconform](https://github.com/yannh/kubeconform) in strict mode. It checks `k8s/`, both Argo CD Applications (against the Argo CD schema), and the rendered `observability/` kustomization. Images are published only when this job and `golden-gate` both pass.

To roll back, revert the promotion commit on a new branch and merge the reviewed revert. Do not edit the running Deployment. Argo CD's self-heal will undo the change.

## Verification record

On 23 December 2026, on the minikube node (Kubernetes v1.37.0, 12 CPUs, 15.3 GiB allocatable, `standard` storage class), we verified:

- **Dry run.** `kubectl apply --dry-run=server` accepted every object in `k8s/` and both Argo CD Applications.
- **Sync from the branch.** Before merge, `mos-assistant` was applied pointing at `feat/mohammad-serving-gitops` and synced revision `59d7b7f`. `churn-api`, `mos-assistant` and `mos-monitoring` all reported `Synced` and `Healthy`.
- **Problem found.** The first Ollama rollout failed with `exceeded its progress deadline`. The image pull waited behind the other pulls for almost 10 minutes, and the default deadline is 600 seconds. The pod became ready once the pull finished. We set `progressDeadlineSeconds: 1800` in [k8s/ollama.yaml](../k8s/ollama.yaml) so the first start is not reported as failed.
- **Model.** `ollama list` in the pod showed `qwen2.5:1.5b` with digest `65ec06548149`, the same digest that was benchmarked.
- **Smoke test.** It passed in both languages against agent image `f3416ee` and predictor `c9b2b62`. The Arabic request returned `support` with probability 0.827. The English request returned `billing`.
- **Latency.** 16/16 correct, mean 1.98 s per request with the compact prompt ([reports/models/minikube.json](../reports/models/minikube.json)).
- **Monitoring.** Prometheus scraped `mos-agent` as `up` and counted the requests. Jaeger listed the `mos-agent` service. Rules `MosAvailabilityLow` and `MosScrapeDown` were loaded. The Grafana dashboard `mos-ops` returned HTTP 200.

## Fault rehearsal on minikube

On 23 December 2026 we rehearsed the demo fault on the cluster, following the [runbook](runbook.md). The agent and the monitoring stack were reached through port-forwards.

| Step | Observed |
|---|---|
| 7 healthy requests with `scripts.traffic` | All 200 |
| Pause auto-sync on `mos-assistant` and run `kubectl -n mos scale deploy ollama --replicas=0`. Without the pause, self-heal undoes the change within seconds. | Ollama pod deleted |
| 24 requests, plus one English request | All 502 with `{"detail":"ollama failed"}` |
| Jaeger trace of the failed request | `tool.predict` (6 ms) and `retrieval.playbook` succeeded. `llm.chat` failed after about 1 s, and `POST /ask` is marked as an error. The fault is in Ollama, not Project 1. |
| Availability recording rule | Fell to about 27% |
| `MosAvailabilityLow` | Pending, then firing about 95 seconds after the first failure |
| Re-apply `argocd/application.yaml` to turn auto-sync back on | Self-heal restored `replicas: 1` from Git. The model was still on the PVC, so the first request returned 200 about 14 seconds later, with spans `POST /ask`, `tool.predict`, `retrieval.playbook` and `llm.chat`. |

The fix comes from Git, not from a manual `kubectl scale`. As in the runbook, the alert keeps firing until the failed requests leave the 30-minute window.
