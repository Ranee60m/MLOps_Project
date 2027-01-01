# Choosing a model for the retention assistant

**Use `qwen2.5:3b` for Group 35's noncommercial AI381 evaluation.** It matches the [Lab 6 CPU chooser](https://github.com/Ranee60m/ai381-portfolio/blob/93bd016cc7dd08e26a7c73563b071ffeecaf28f6/lab6/llm/choose_model.py) and the [model Lab 6 measured](https://github.com/Ranee60m/ai381-portfolio/blob/93bd016cc7dd08e26a7c73563b071ffeecaf28f6/lab6/README.md). The smaller candidate was faster, cheaper and less memory-intensive in the matched laptop trials. Those trials showed no accuracy advantage for 3B.

## Quality and Arabic

The model selects one eligible ID. The [playbook](agent/playbook.py) supplies the approved English or Arabic sentence. Correctness measures whether the model understood the question well enough to choose the intended action. It says little about free-form writing, fluency or other dialects.

Both candidates chose the intended action in 16/16 compact-prompt trials, including 8/8 Arabic, on the comparison laptop. That covers only eight distinct questions. On the independent [release set](docs/evaluation.md), 3B passed locally with 8/8 and on [PR #8 at `f779b43`](https://github.com/Ranee60m/MLOps_Project/actions/runs/53011322896/job/164141739314) with 7/8. Both scored 4/4 Arabic. CI missed the English outage question, as the earlier 1.5B CI run did. The margin above the overall release threshold in that 3B CI run was zero.

## Matched comparison on 23 December 2026

The team used a Windows 11 laptop with an AMD Ryzen 5 7500F (six cores), 31 GB RAM, a GeForce RTX 5060 Ti with 16 GB VRAM and native Ollama 0.40.2. Project 1 reported `38839de`. CPU trials hid the GPU with `CUDA_VISIBLE_DEVICES=-1`. Each row is the compact variant of a paired run, with four Arabic and four English questions repeated twice. Both candidates averaged 128 input tokens. Estimates allocate USD 0.10 per busy machine-hour.

| Model and raw data | Correct | Arabic | Mean seconds | Estimated USD / 1,000 | Loaded memory recorded by team |
|---|---:|---:|---:|---:|---:|
| [qwen2.5:1.5b CPU](reports/models/a-cpu.json) | 16/16 | 8/8 | 0.2891 | 0.00803 | 1.2 GB |
| [qwen2.5:3b CPU](reports/models/b-cpu.json) | 16/16 | 8/8 | 0.5668 | 0.01575 | 2.2 GB |
| [qwen2.5:1.5b GPU](reports/models/a.json) | 16/16 | 8/8 | 0.0539 | 0.00150 | Unrecorded |
| [qwen2.5:3b GPU](reports/models/b.json) | 16/16 | 8/8 | 0.0840 | 0.00233 | Unrecorded |

The larger model took about 1.96 times as long on the laptop CPU. The reports include all full-prompt trials and digests beginning with `65ec06548149` for 1.5B and `357c53fb659c` for 3B. Memory observations came from the team's original memo. The benchmark JSON measures response time, tokens and actions.

## CPU deployment and hardware limits

On 24 December 2026 both automatic detection and `--cpu` selected `qwen2.5:3b` on a Linux workspace reporting 10 GB memory and no NVIDIA GPU. The chooser selects a hardware profile. It does not measure pod headroom. To reproduce it, run the following commands in a disposable copy of the linked portfolio's `lab6` directory. Each invocation writes `llm/.env`. A GPU laptop may give a different automatic result.

```sh
python -m llm.choose_model
python -m llm.choose_model --cpu
```

### Verify the demo machine

On 1 January 2027 the pinned chooser again returned `qwen2.5:3b` for both modes in the Linux workspace (10 GB reported, no NVIDIA GPU detected). On the same day we ran it on the Windows demo machine (GeForce RTX 5060 Ti with 16 GB, 31 GB RAM). It selected `qwen3:4b-instruct` automatically for the GPU and `qwen2.5:3b` with `--cpu`. The [Lab 6 minikube instructions](https://github.com/Ranee60m/ai381-portfolio/blob/93bd016cc7dd08e26a7c73563b071ffeecaf28f6/lab6/README.md#start-the-local-services) use the CPU setup. Our [pod](k8s/ollama.yaml) requests no GPU, so we use the CPU recommendation. To repeat the check without changing `llm/.env`, run this from that revision's `lab6` folder.

```sh
python -c "from llm.choose_model import choose; print('Auto', choose()); print('CPU', choose(force_cpu=True))"
```

### Resource limits

The [deployment](k8s/ollama.yaml) uses Ollama 0.6.8 for local quantized CPU inference and schema-constrained JSON. It allows one loaded model and one concurrent request, with a 2 CPU and 4 GiB limit. The [3B paired run](reports/paired-qwen-3b.json) used a shared 2-CPU quota and 8 GiB memory limit on Linux. Ollama reported 2.44 GB loaded, all on CPU. [COST.md](COST.md) gives the measurements, rate assumption and limitations. CI also exercised 3B with the deployment's CPU and memory limits. The minikube container needs headroom beyond the pod limit, as the demo machine showed.

**3B on the demo machine, 1 January 2027.** With the minikube container limited to 6 GiB, loading 3B filled its memory. The Kubernetes API stopped responding and the first request returned 504 after 94.63 s. After we raised the limit to 9 GiB, both smoke examples passed with agent image `644c5bb` and predictor `c9b2b62`. The Arabic request took 12.51 s including the model load, and the English request took 3.66 s. `ollama ps` reported 2.4 GB on 100% CPU, and `kubectl top` showed about 2.2 GiB for the pod after inference. The whole container, which also runs unrelated course workloads, reached about 7.85 GiB in our samples. This was a smoke check. It does not replace a paired benchmark. See the [deployment guide](docs/deployment.md#3b-check-on-the-demo-machine).

**Previous cluster measurement.** On the original node (12 CPUs and 15.3 GiB allocatable), the [1.5B minikube run](reports/models/minikube.json) used Ollama 0.6.8 with predictor `c9b2b62`. The team observed 2 CPUs and 1.6 GiB peak usage. Full prompts averaged 3.4526 s and USD 0.09591 per 1,000. Compact prompts averaged 1.9806 s and USD 0.05502 per 1,000. Both scored 16/16, including 8/8 Arabic. Only the previous model has a paired benchmark on the cluster.

## License and data residency

| Candidate | Publisher's terms | Implication |
|---|---|---|
| `qwen2.5:1.5b` | [Apache License 2.0](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct/blob/main/LICENSE) | Permits commercial use subject to its terms. |
| `qwen2.5:3b` | [Qwen Research License Agreement, sections 1(i) and 2](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/main/LICENSE) | Covers noncommercial research or evaluation. Obtain a separate license from Alibaba Cloud before commercial use. |

Both candidates use the same network path. With the supplied manifests, Project 1 receives the five customer fields within the cluster. Ollama receives the question, probability and eligible labels. Traces and metrics go to the local monitoring service. No hosted LLM processes prompts. Image and model downloads contact external registries and expose the requested artifact and network address. The cluster location and any operator overrides determine the actual data boundary. Use synthetic data for the demo.

## Decision and trade-off

Choose 3B for the CPU course deployment and accept its additional latency and memory use. Keep 1.5B as the lower-cost comparison and historical rollback option. A commercial retention product would require a new license review and broader evaluation on representative questions. The current results support the course exercise only.
