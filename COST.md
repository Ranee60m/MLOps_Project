# Cost of a recommendation

Replacing complete playbook sentences with short topic labels reduced **mean input tokens by 35.4%** and **mean processing time by 48.5%** in our final paired run. Both variants selected the intended action in 16 of 16 trials, covering eight distinct questions. The short version is the default in [the agent](agent/pipeline.py).

## What we measured

| Per request unless indicated | Full playbook sentences | Short bilingual labels |
|---|---:|---:|
| Mean prompt tokens | 198.25 | 128.00 |
| Mean generated tokens | 6.00 | 6.00 |
| Mean elapsed seconds | 4.0909 | 2.1077 |
| Median elapsed seconds | 3.9545 | 2.1327 |
| Correct actions | 16 / 16 | 16 / 16 |
| Correct actions on Arabic prompts | 8 / 8 | 8 / 8 |
| Estimated USD per request | 0.00011364 | 0.00005855 |
| Estimated USD per 1,000 requests | 0.11364 | 0.05855 |

[Raw paired measurements](reports/paired-qwen.json) include elapsed time, token counts, model identifiers, expected actions and observed actions. [The benchmark code](scripts/benchmark.py) contains the eight synthetic inputs and the calculation.

### Price assumption

Ollama runs locally with no external per-token API charge. The dollar values are **illustrative compute allocations**. We assume USD 0.10 per hour for the entire machine, with one request at a time and no idle time. Replace that rate with your actual machine price to estimate your deployment.

- Unit cost = mean elapsed seconds × hourly machine rate ÷ 3,600.
- For the compact run, 2.1077 × 0.10 ÷ 3,600 ≈ USD 0.00005855 per request.
- Estimated savings per 1,000 requests are about USD 0.0551. Totals use unrounded measurements.

We measured time and tokens. We did not measure an electricity bill or a cloud invoice. The calculation excludes startup, idle capacity, data transfer, storage and monitoring. A permanently running node still incurs its hourly cost. The lower time per request frees capacity on that node.

## Reproduce the experiment

Start Project 1 and Ollama using the [local setup](README.md#run-project-2-locally). In the Project 2 environment, run the following command. Choose a fresh output path to preserve the committed results.

```sh
python -m scripts.benchmark --model qwen2.5:1.5b --hourly-usd 0.10 --repeats 2 --out reports/local-run.json
```

The experiment ran on 21 December 2026 with CPU inference, a 2-CPU quota and an 8 GiB memory limit. It used Ollama 0.6.8, Qwen2.5 1.5B Q4_K_M, Python 3.12 and a locally trained [Project 1 revision](https://github.com/mohammadomari2005-dev/MLOps-project-1/tree/38839de9cbc689427cbc35e581d7e10a1bbbf435). The report stores the full Ollama model digest.

One warm-up is excluded. The program sends four Arabic and four English questions twice per variant, swapping the order across repeats. It calls the same agent function as the API, including both live HTTP dependencies and retrieval. Timing excludes client-to-agent HTTP, request parsing and the warm-up. The same customer fields, eligible actions, JSON schema, temperature and seed are used in each pair. Ollama reports prompt and generated tokens. Runs are sequential, and caching, workload and CPU differences can affect elapsed time.

## What changed after the first run

In the [first run](reports/initial-labels.json), the compact version chose a general follow-up instead of support for the same Arabic question twice, scoring 14/16. It used the labels “طلبات الدعم الفني” and “متابعة عامة”. We changed these to “متابعة مشكلات الدعم التي لم تُحل” and “تحسين الخدمة عمومًا” to distinguish unresolved support cases from broad service improvement. We kept the questions and expected IDs fixed, then reran both variants.

This is a small tuning set. It checks action selection and cannot establish general Arabic proficiency. The release gate should use independent questions. Repeat the comparison on the selected Lab 6 deployment before forecasting costs there.
