# Operating the agent on minikube

Argo CD deploys three applications to one minikube cluster. Project 1 stays in its own repository. This repository holds the agent, the LLM server and the monitoring stack.

| Argo CD application | Source | Namespace | What it runs |
|---|---|---|---|
| `churn-api` | [Project 1](https://github.com/mohammadomari2005-dev/MLOps-project-1) `k8s/` on `main` | `default` | The churn model behind `POST /predict` |
| `mos-assistant` ([application.yaml](../argocd/application.yaml)) | `k8s/` on `main` | `mos` | `mos-agent` and `ollama` |
| `mos-monitoring` ([monitoring.yaml](../argocd/monitoring.yaml)) | `observability/` on `main` | `mos` | Prometheus, Jaeger and Grafana in `mos-monitor` |

## Serving Qwen2.5 3B

The [Lab 6 CPU choice](../MODEL_SELECTION.md) is `qwen2.5:3b` for noncommercial evaluation. The [Ollama manifest](../k8s/ollama.yaml) defines an immutable ConfigMap, `mos-model-qwen25-3b`. Its `tag` key feeds both `MODEL_TAG` in Ollama and `OLLAMA_MODEL` in the [agent](../k8s/agent.yaml). Change the ConfigMap name and both references together for a future model release. This changes both pod templates and avoids leaving stale environment variables in running pods. The [configuration test](../tests/test_model_config.py) checks the references against Python and CI.

| Component | Image | Requests | Limits |
|---|---|---|---|
| Ollama | `ollama/ollama:0.6.8` | 500m CPU, 1 GiB | 2 CPUs, 4 GiB |
| Agent | [`ghcr.io/ranee60m/mlops_project:644c5bb`](../k8s/agent.yaml) pinned by digest | 100m CPU, 128 MiB | 1 CPU, 512 MiB |

The 10 GiB `ollama-cache` PVC can hold the roughly 1.93 GB 3B download and the earlier 986 MB model. Check free space if other models share it. The single replica uses `Recreate` for its ReadWriteOnce volume. Plan for a serving interruption during replacement. One parallel slot and one loaded model limit memory demand. The local [3B experiment](../COST.md) used a shared 8 GiB workspace. On the demo machine a 6 GiB minikube container was too small for 3B with the other workloads. See the [check on the demo machine](#3b-check-on-the-demo-machine).

- The post-start hook waits for the server, checks `ollama show "$MODEL_TAG"` and pulls the tag if absent. A cached tag is reused. An upstream tag can change, so check the digest as well.
- Startup and liveness probe `/api/version`. The startup probe allows 90 attempts at 10-second intervals. Readiness requires the selected tag to be installed. It does not warm the weights.
- Agent probes call `/health` locally. Dependency failures surface through `/ask`. Allow for the 5-second prediction timeout and 90-second Ollama read timeout. A burst can queue behind a single generation.
- The single agent replica uses `Recreate` so two versions of the model validator cannot serve requests at the same time during a Deployment upgrade. Schedule a short interruption for the image pull and startup. Check readiness and run both smoke examples before recording.
- The 1,800-second deployment progress deadline accommodates a cold image pull and model download. Check events and logs if the rollout stalls.

## Deploy

Use a cluster you administer. Both Project 2 Applications track `main` and self-heal. Check that your local manifests match the remote branch before applying them.

1. Start minikube with Argo CD installed in `argocd`. Check its memory limit with `docker stats --no-stream minikube` when using the Docker driver. We use 9 GiB. Verify a default storage class with `kubectl --context minikube get storageclass`. Check that the node can reach GHCR, Docker Hub and the Ollama registry.
2. If needed, apply Project 1's `argocd/application.yaml` from its repository root with `kubectl --context minikube apply -f argocd/application.yaml`.
3. From the Project 2 root run the commands below. Wait for all three applications to show `Synced` and `Healthy`. Refresh if Argo CD has not yet reconciled. Check that `ollama list` shows `qwen2.5:3b` with ID `357c53fb659c` for the measured build.

```sh
kubectl --context minikube apply -f argocd/application.yaml -f argocd/monitoring.yaml
kubectl --context minikube -n argocd get applications
kubectl --context minikube -n mos rollout status deploy/ollama --timeout=30m
kubectl --context minikube -n mos rollout status deploy/mos-agent
kubectl --context minikube -n mos exec deploy/ollama -- ollama list
kubectl --context minikube -n mos get configmap mos-model-qwen25-3b -o jsonpath='{.data.tag}'
```

4. Start each port-forward in a separate terminal. Stop any local services using the same ports first.

```sh
kubectl --context minikube -n default port-forward svc/churn-api 8101:80
kubectl --context minikube -n mos port-forward svc/mos-agent 8102:8000
kubectl --context minikube -n mos port-forward svc/mos-monitor 3000:3000 9090:9090 16686:16686
```

5. Run `python -m scripts.smoke --model qwen2.5:3b --agent-url http://127.0.0.1:8102 --predict-url http://127.0.0.1:8101/predict`. Check `kubectl --context minikube -n mos top pods` during traffic if metrics-server is installed. See the [runbook](runbook.md) for [Grafana](http://127.0.0.1:3000/d/mos-ops) and [Jaeger](http://127.0.0.1:16686).

## Verify the live applications after a merge

From the Project 2 repository root on the laptop running minikube, use Python 3.12 with Git and kubectl on the path.

```sh
python -m scripts.check_deployment
```

This [read-only check](../scripts/check_deployment.py) reads the three Applications in the `argocd` namespace using the `minikube` context. It checks each source repository, directory, destination namespace and branch. A passing result requires `main`, `Synced`, `Healthy` and the current Git commit for each repository. The Git revision and the deployed Docker image tag can differ because the image is promoted separately.

Keep the timestamp and three output lines as evidence. A nonzero exit means a mismatch or an unavailable service. If Argo CD is still reconciling, wait for its next refresh and run the check again. If a row shows a feature branch, check the live Application's target revision against the manifest in Git. Run the bilingual smoke test in step 5 to verify the application responses.

## Release, demo and rollback

[PR #8](https://github.com/Ranee60m/MLOps_Project/pull/8) changed the model configuration and added response validation. The previous image `f3416ee` could read the new configuration before it had that validation code. The [release job for `644c5bb`](https://github.com/Ranee60m/MLOps_Project/actions/runs/53150655888/job/164589571825) published both changes in the agent image. The manifest pins the GHCR index digest so the same bytes are pulled even if the tag is reused. A runtime may report the platform-specific digest in its image ID.

1. After review and merge, wait for [Evaluate and release](../.github/workflows/evaluate.yml) on `main`. Both `manifests` and `golden-gate` must pass. Verify that `publish` built the image, tested its health and pushed it to GHCR. The PR workflow skips publication.
2. For a new agent build, copy the published tag from the successful job summary and the digest from the push log. Verify with `docker buildx imagetools inspect ghcr.io/ranee60m/mlops_project:<tag>`. Update the complete `image: ...:<tag>@sha256:<digest>` in [agent.yaml](../k8s/agent.yaml) through a promotion PR. A change confined to docs, verification scripts or the pin itself does not change the application packaged by the [Dockerfile](../Dockerfile).
3. After its checks and review, merge the promotion. Allow Argo CD to refresh or select *Refresh* in the UI. Check `kubectl --context minikube -n mos get deploy mos-agent -o jsonpath='{.spec.template.spec.containers[0].image}'`. Verify the revision, model ID and bilingual smoke output again.
4. For the demo, show the actual PR, its gate summary and the Argo CD revision separately. Follow one trace and use the [fault exercise](runbook.md#diagnose-a-fault) on the demo cluster with permission.

**Rollback.** Reverting only the image pin leaves the 3B ConfigMap active. For a full rollback, restore the previous image and model configuration together on a new branch. Review the diff against [the original main revision](https://github.com/Ranee60m/MLOps_Project/tree/9d2ac288238f00f669ad54226eb03a6bb71510f3). Preserve subsequent independent work. Merge the reviewed rollback through CI, wait for sync and rerun smoke against the restored tag. Keep the PVC. Direct pod edits are subject to self-healing.

## Rehearse on a disposable minikube cluster

In GitHub Actions select [Rehearse main on minikube](../.github/workflows/minikube.yml) and choose **Run workflow**. The job creates its own cluster on a hosted Linux runner. It syncs the three applications from their public `main` branches, runs both examples, checks Grafana and Prometheus and finds the Arabic trace in Jaeger. It then stops Ollama on that runner, checks 25 failed calls, verifies the failed LLM span and waits for `MosAvailabilityLow` to fire. It restores self-healing and checks both languages and a new trace. A successful response can return while the alert still includes earlier failures in its rolling window.

The rehearsal also runs on PRs editing that workflow. It always tests the **released main branches**. The regular release gate tests the proposed code. The rehearsal needs no laptop credentials, cannot verify the state of the team's laptop and does not publish an image. Before the live demo, repeat the application and smoke checks on the actual demo machine.

## 3B check on the demo machine

On 1 January 2027 we checked revision `16b12a2` on the Windows demo machine, using minikube with the Docker driver and Kubernetes v1.37.0.

| Step | Observed |
|---|---|
| Argo CD | `churn-api`, `mos-assistant` and `mos-monitoring` were `Synced` and `Healthy` at the current `main` of their repositories |
| First request with a 6 GiB container limit | 504 after 94.63 s. In Jaeger `tool.predict` and `retrieval.playbook` succeeded and `llm.chat` failed |
| Cause | Container memory reached 5.77 of 6 GiB with no swap. Disk reads climbed by hundreds of gigabytes and the Kubernetes API timed out |
| Fix | Raised the container limit to 9 GiB without a restart |
| Repeat of the same check | Arabic returned `support` (0.827) in 12.51 s including the model load. English returned `billing` (0.012) in 3.66 s. Both matched `/predict` |
| Monitoring | Both traces had all four spans. Prometheus scraped the agent and both alert rules were inactive |

The container reached about 7.85 GiB in our samples. It also runs unrelated course workloads, so a cluster with only these three applications should need less. To change the limit on a running cluster that uses the Docker driver:

```sh
docker update --memory 9g --memory-swap 9g minikube
```

The command does not change the memory value saved in the minikube profile. Check the limit again after recreating the cluster. Ollama unloads an idle model after about five minutes, so send one request shortly before a demo.

## Historical 1.5B verification record

On 23 December 2026, on the minikube node (Kubernetes v1.37.0, 12 CPUs, 15.3 GiB allocatable, `standard` storage class), the team recorded the following checks for the previous model.

- **Dry run.** `kubectl apply --dry-run=server` accepted every object in `k8s/` and both Argo CD Applications.
- **Sync from the branch.** Before merge, `mos-assistant` was applied pointing at `feat/mohammad-serving-gitops` and synced revision `59d7b7f`. `churn-api`, `mos-assistant` and `mos-monitoring` all reported `Synced` and `Healthy`.
- **Problem found.** The first Ollama rollout failed with `exceeded its progress deadline`. The image pull waited behind the other pulls for almost 10 minutes, and the default deadline is 600 seconds. The pod became ready once the pull finished. We set `progressDeadlineSeconds: 1800` in [k8s/ollama.yaml](../k8s/ollama.yaml) so the first start is not reported as failed.
- **Model.** `ollama list` in the pod showed `qwen2.5:1.5b` with digest `65ec06548149`, the same digest that was benchmarked.
- **Smoke test.** It passed in both languages against agent image `f3416ee` and predictor `c9b2b62`. The Arabic request returned `support` with probability 0.827. The English request returned `billing`.
- **Latency.** 16/16 correct, mean 1.98 s per request with the compact prompt ([reports/models/minikube.json](../reports/models/minikube.json)).
- **Monitoring.** Prometheus scraped `mos-agent` as `up` and counted the requests. Jaeger listed the `mos-agent` service. Rules `MosAvailabilityLow` and `MosScrapeDown` were loaded. The Grafana dashboard `mos-ops` returned HTTP 200.

## Historical 1.5B fault rehearsal on minikube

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

Git restored the desired replica count. As in the runbook, the alert keeps firing until the failed requests leave the 30-minute window.
