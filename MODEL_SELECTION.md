# Model selection

We compared two Ollama models for the retention agent: `qwen2.5:1.5b` and `qwen2.5:3b`. Both selected the intended action in every compact-prompt benchmark trial, in Arabic and English. On CPU, which is what the minikube pod gets, the 1.5B model was about twice as fast, used about half the memory, and has a permissive license. **We selected `qwen2.5:1.5b`.**

## Test machine

- AMD Ryzen 5 7500F (6 cores), 31 GB RAM, NVIDIA GeForce RTX 5060 Ti 16 GB, Windows 11
- Ollama 0.40.2 (native Windows app), predictor `38839de` (pinned Project 1 baseline), run on 23 December 2026
- The minikube node has 12 CPUs and 15.3 GiB allocatable. The Ollama pod is limited to 2 CPUs and 4 GiB.

## CPU model recommendation

On 24 December 2026 we ran the [original model chooser](https://github.com/Ranee60m/ai381-portfolio/blob/93bd016cc7dd08e26a7c73563b071ffeecaf28f6/lab6/llm/choose_model.py) in a separate Linux workspace. The default check detected no NVIDIA GPU. Both the default and the explicit CPU check returned `qwen2.5:3b`. The memory reading describes the workspace host. The Windows benchmark laptop and the minikube pod have different resources.

```text
$ python -m llm.choose_model
Your laptop: no NVIDIA GPU found, 10 GB of memory.
Chosen: qwen2.5:3b (CPU), saved in llm/.env

$ python -m llm.choose_model --cpu
Your laptop: CPU chosen with --cpu, 10 GB of memory.
Chosen: qwen2.5:3b (CPU), saved in llm/.env
```

The chooser recommends a model by hardware class. Our [deployment](k8s/ollama.yaml) uses `qwen2.5:1.5b`, which differs from the CPU recommendation. On the same 16 CPU trials, both candidates selected all 16 actions correctly. The 1.5B model took 0.2891 s per request against 0.5668 s for 3B, used less memory and has a more permissive license. Only 1.5B has a recorded minikube benchmark.

To reproduce the hardware check on the demo laptop, run the two commands above from the pinned portfolio's `lab6` directory in a disposable checkout. The chooser writes `llm/.env` there. Record the automatic and CPU choices separately because the pod uses CPU even when the laptop has a GPU.

## Results

Each row has 16 trials: eight synthetic questions (four Arabic, four English), each asked twice, with the order swapped between repeats. They use the compact prompt that the agent ships with. The same customer fields, eligible actions, JSON schema, temperature and seed were used for both models. The cost column assumes USD 0.10 per machine-hour, as in [COST.md](COST.md). It is a compute allocation, not a bill.

### CPU only (matches the minikube deployment)

A second Ollama server ran with the GPU hidden (`CUDA_VISIBLE_DEVICES=-1`), using all six host cores. The pod is limited to 2 CPUs, so expect slower times in the cluster.

| Model | Correct | Arabic | Mean seconds | Mean input tokens | Estimated USD per 1000 | Loaded memory |
|---|---:|---:|---:|---:|---:|---:|
| qwen2.5:1.5b | 16/16 | 8/8 | 0.2891 | 128 | 0.00803 | 1.2 GB |
| qwen2.5:3b | 16/16 | 8/8 | 0.5668 | 128 | 0.01575 | 2.2 GB |

### The selected model on minikube

We measured the deployed `ollama` pod (Ollama 0.6.8, limit 2 CPUs and 4 GiB) through a port-forward, with Project 1 served by its own Argo CD application (predictor `c9b2b62`). Peak use was 2000m CPU and 1.6 GiB memory.

| Model | Correct | Arabic | Mean seconds | Mean input tokens | Estimated USD per 1000 |
|---|---:|---:|---:|---:|---:|
| qwen2.5:1.5b, compact prompt | 16/16 | 8/8 | 1.9806 | 128 | 0.05502 |
| qwen2.5:1.5b, full prompt | 16/16 | 8/8 | 3.4526 | 198.25 | 0.09591 |

[Cluster run](reports/models/minikube.json). The compact prompt is about 43% faster here, close to the 48% measured in [COST.md](COST.md). Scaling by the 3B model's CPU ratio above (0.57 s against 0.29 s), the 3B model would take roughly 4 s per request in this pod. That estimate was not measured.

### GPU (the laptop's default Ollama)

| Model | Correct | Arabic | Mean seconds | Mean input tokens | Estimated USD per 1000 |
|---|---:|---:|---:|---:|---:|
| qwen2.5:1.5b | 16/16 | 8/8 | 0.0539 | 128 | 0.00150 |
| qwen2.5:3b | 16/16 | 8/8 | 0.0840 | 128 | 0.00233 |

Raw measurements: [CPU A](reports/models/a-cpu.json), [CPU B](reports/models/b-cpu.json), [GPU A](reports/models/a.json), [GPU B](reports/models/b.json), [minikube](reports/models/minikube.json). Each file holds the full model digest (`65ec06548149…` for 1.5B, `357c53fb659c…` for 3B), every trial, and the full-prompt variant.

The test only measures action selection on eight questions. Both models are already at the maximum score, so it cannot separate them on quality or measure general Arabic fluency. The agent renders reviewed Arabic text from the playbook, so the LLM only has to understand the question, not write Arabic. That reduces how much Arabic generation quality matters here. The golden set in CI ([docs/evaluation.md](docs/evaluation.md)) is the independent release check.

## License

| Model | License | Source |
|---|---|---|
| qwen2.5:1.5b | Apache License 2.0. Commercial use is allowed. | `ollama show qwen2.5:1.5b --license`, [Qwen2.5-1.5B-Instruct LICENSE](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct/blob/main/LICENSE) |
| qwen2.5:3b | Qwen Research License. Non-commercial research use only; commercial use needs a separate agreement. | `ollama show qwen2.5:3b --license`, [Qwen2.5-3B-Instruct LICENSE](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/main/LICENSE) |

A retention assistant for a telecom provider is a commercial use, so the 3B license would block a real deployment without that separate agreement.

## Data residency

- **Inference.** Both models run inside Ollama on the same machine or cluster. Prompts, customer fields and answers are never sent to a hosted LLM or to the model publisher.
- **Model download.** `ollama pull` fetches the weights from the Ollama registry (`registry.ollama.ai`) once, then caches them on the `ollama-cache` volume. That request reveals the machine's IP address and the model name, but no customer data.
- **Other traffic.** The cluster pulls the agent image from GHCR. Calls to Project 1 stay inside the cluster (`churn-api.default`). Traces and metrics stay in the in-cluster `mos-monitor` service.
- **Residency.** Residency is the same for both models, because it depends on where the cluster runs, not on which model it uses.

## Decision

We selected `qwen2.5:1.5b`.

- **Quality and Arabic.** Both models chose the intended action in all 16 trials, including the 8 Arabic ones, so quality did not separate them on this set.
- **Latency and cost.** On CPU, the 1.5B model answered in 0.29 s against 0.57 s and loaded in about half the memory. In the 2-CPU pod it takes about 2 s per request. The 3B model would roughly double that and the compute cost per request.
- **License.** The 1.5B model's Apache 2.0 license allows commercial use. The 3B model's research license does not.
- **Data residency.** The two models are the same here, as described above.

The trade-off we accept is that a larger model could be more robust on questions outside our eight-question set. Two things reduce that risk: the golden-set gate in CI catches regressions before release, and the playbook limits the LLM to choosing between reviewed actions. If a future evaluation shows wrong choices, the next candidate to measure would be a larger model with a permissive license, such as `qwen2.5:7b` (Apache 2.0). It would need a larger memory limit.
