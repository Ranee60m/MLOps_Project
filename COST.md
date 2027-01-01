# Cost of a Qwen2.5 3B recommendation

Can we shorten the prompt without losing the intended action in English or Arabic? The [agent](agent/pipeline.py) normally sends short topic labels and renders the full answer after validating the selected ID. We measured the same pipeline with full playbook sentences and compact labels.

## Results on 31 December 2026

**Compact labels reduced mean elapsed time and estimated compute cost by 47.25%.** The compact prompt was faster in all 16 pairs. Mean input tokens fell by 35.44%, or 34.23% counting both input and output. Both variants selected all intended actions, including all eight Arabic trials.

| Per request unless indicated | Full sentences | Compact labels |
|---|---:|---:|
| Mean input tokens | 198.25 | 128.00 |
| Mean output tokens | 7.00 | 7.00 |
| Mean seconds | 12.0582 | 6.3601 |
| Median seconds | 11.1776 | 6.3064 |
| Correct actions | 16/16 | 16/16 |
| Correct Arabic actions | 8/8 | 8/8 |
| Correct English actions | 8/8 | 8/8 |
| Estimated USD per request | 0.00033495 | 0.00017667 |
| Estimated USD per 1,000 | 0.33495 | 0.17667 |

[Raw paired measurements](reports/paired-qwen-3b.json) contain both runs of each question, elapsed seconds, tokens, expected and observed actions, the model digest and predictor version. The [independent release check](docs/evaluation.md) uses different questions.

## Measurement conditions

- Linux x86-64 cloud workspace, Intel Xeon Platinum 8573C. Three logical CPUs visible, shared quota of two CPUs and 8 GiB RAM. The agent, predictor and native Ollama shared that quota. Local monitoring services were also running.
- Python 3.12.14, Ollama 0.6.8 on CPU with one parallel slot, one loaded model and 4,096-token context. The model was `qwen2.5:3b` Q4_K_M, digest `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`. Ollama reported 2,443,821,056 bytes loaded via `/api/ps`, with zero VRAM. That figure excludes other processes and is not a pod peak.
- The [pinned Project 1 baseline](https://github.com/mohammadomari2005-dev/MLOps-project-1/tree/38839de9cbc689427cbc35e581d7e10a1bbbf435) was trained locally and served by FastAPI. The live model version was `38839de`.
- [The benchmark](scripts/benchmark.py) excluded one warm-up, then sent four English and four Arabic questions twice per variant. The two variants alternated order across repeats. Each pair used the same customer, eligible IDs, JSON schema, seed 35, temperature zero and 48-token output limit.
- Timing covers `advise`, including the two HTTP calls, retrieval, validation and rendering. It excludes the external client-to-agent round trip. Ollama supplied both token counts. Requests ran sequentially.

## Converting time to an estimated cost

We measured tokens and time. The price is an **assumed USD 0.10 per busy machine-hour**. Unit cost is mean seconds × 0.10 ÷ 3,600. Multiply by 1,000 for the last row. For the compact prompt, 6.3601464375 × 0.10 ÷ 3,600 ≈ USD 0.00017667. Estimated savings are USD 0.15828 per 1,000 requests. Reductions use `100 × (full − compact) / full` with the original timing samples. A fixed hourly rate makes the cost reduction proportional to the mean time saved.

Ollama has no hosted per-token charge here. This estimate excludes idle capacity, cold starts, storage, network, monitoring charges and electricity bills. A continuously provisioned machine still incurs its hourly rate. Prefix reuse, contention, processor type and the small sample affect latency. The test measures action selection on eight distinct questions. Do not extrapolate it to free-form Arabic generation or to minikube without measuring there.

The new compact mean of 6.36 seconds was slower than the historical 1.5B mean of 2.11 seconds. The 3B runner used three threads under a two-CPU quota, and the workspace recorded CPU throttling. Ollama used its optimized CPU backend with no GPU offload. The larger weights and scheduling contention are plausible contributors. The runs were not a controlled comparison on one host, so the gap cannot be attributed to model size alone. The [matched laptop comparison](MODEL_SELECTION.md) also found 3B slower.

## Reproduce

Start Project 1 and the agent environment as in the [README](README.md#run-project-2-locally). For a matching local server use Ollama 0.6.8 with `OLLAMA_NUM_PARALLEL=1` and `OLLAMA_MAX_LOADED_MODELS=1` set before `ollama serve`. Run these commands in another terminal from the Project 2 root. Choose a fresh output path for every run.

```sh
ollama pull qwen2.5:3b
ollama list
python -m scripts.benchmark --model qwen2.5:3b --hourly-usd 0.10 --repeats 2 --out reports/local-3b.json
ollama ps
```

## Historical Qwen2.5 1.5B evidence

The [21 December 2026 run](reports/paired-qwen.json) used `qwen2.5:1.5b` Q4_K_M on CPU, a two-CPU quota, 8 GiB, Ollama 0.6.8, Python 3.12 and predictor `38839de`. Keep these results separate from the new 3B measurement.

| Historical metric | Full | Compact |
|---|---:|---:|
| Mean input / output tokens | 198.25 / 6 | 128 / 6 |
| Mean / median seconds | 4.0909 / 3.9545 | 2.1077 / 2.1327 |
| Correct overall / Arabic | 16/16 and 8/8 | 16/16 and 8/8 |
| Estimated USD per request | 0.00011364 | 0.00005855 |
| Estimated USD per 1,000 | 0.11364 | 0.05855 |

For 1.5B, prompt tokens fell 35.4% and mean time fell 48.5%. In the [earlier tuning run](reports/initial-labels.json), the compact variant missed the same Arabic support question twice (14/16 overall, 6/8 Arabic). The team replaced “طلبات الدعم الفني” and “متابعة عامة” with “متابعة مشكلات الدعم التي لم تُحل” and “تحسين الخدمة عمومًا”. The questions and intended actions stayed fixed. See the [model memo](MODEL_SELECTION.md) for matched laptop trials and the historical cluster run.
