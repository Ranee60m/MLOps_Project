# Model selection

We compared two Ollama models for the retention agent: `qwen2.5:1.5b` and `qwen2.5:3b`. Both chose the intended action in every trial, in Arabic and English. On CPU, which is what the minikube pod gets, the 1.5B model was about twice as fast, used about half the memory, and has a permissive license. **We selected `qwen2.5:1.5b`.**

## Test machine

- AMD Ryzen 5 7500F (6 cores), 31 GB RAM, NVIDIA GeForce RTX 5060 Ti 16 GB, Windows 11
- Ollama 0.40.2 (native Windows app), predictor `38839de` (pinned Project 1 baseline), run on 23 December 2026
- Lab 6 `choose_model.py` recommendation: **TODO: paste the actual output of the Lab 6 run on this laptop**

## Results

Each row has 16 trials: eight synthetic questions (four Arabic, four English), each asked twice, with the order swapped between repeats. They use the compact prompt that the agent ships with. The same customer fields, eligible actions, JSON schema, temperature and seed were used for both models. The cost column assumes USD 0.10 per machine-hour, as in [COST.md](COST.md). It is a compute allocation, not a bill.

### CPU only (matches the minikube deployment)

A second Ollama server ran with the GPU hidden (`CUDA_VISIBLE_DEVICES=-1`), using all six host cores. The pod is limited to 2 CPUs, so expect slower times in the cluster.

| Model | Correct | Arabic | Mean seconds | Mean input tokens | Estimated USD per 1000 | Loaded memory |
|---|---:|---:|---:|---:|---:|---:|
| qwen2.5:1.5b | 16/16 | 8/8 | 0.2891 | 128 | 0.00803 | 1.2 GB |
| qwen2.5:3b | 16/16 | 8/8 | 0.5668 | 128 | 0.01575 | 2.2 GB |

### GPU (the laptop's default Ollama)

| Model | Correct | Arabic | Mean seconds | Mean input tokens | Estimated USD per 1000 |
|---|---:|---:|---:|---:|---:|
| qwen2.5:1.5b | 16/16 | 8/8 | 0.0539 | 128 | 0.00150 |
| qwen2.5:3b | 16/16 | 8/8 | 0.0840 | 128 | 0.00233 |

Raw measurements: [CPU A](reports/models/a-cpu.json), [CPU B](reports/models/b-cpu.json), [GPU A](reports/models/a.json), [GPU B](reports/models/b.json). Each file holds the full model digest (`65ec06548149…` for 1.5B, `357c53fb659c…` for 3B), every trial, and the full-prompt variant.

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

**TODO (Mohammad, rewrite in your own words):** We selected `qwen2.5:1.5b`. Both models chose the intended action in all 16 trials, including the 8 Arabic ones. On CPU, the 1.5B model answered in 0.29 s against 0.57 s and loads in about half the memory, so it leaves room under the pod's 4 GiB limit. Its Apache 2.0 license allows commercial use, while the 3B model's research license does not. The trade-off we accept is that a larger model could be more robust on questions outside our eight-question set. We rely on the golden-set gate to catch regressions, and the playbook limits the LLM to choosing between reviewed actions.
