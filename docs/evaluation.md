# Release gate

Run `python -m evaluation.gate` from the repository root with the pinned Project 1 baseline on 8101 and Ollama serving qwen2.5:1.5b on 11434. The eight prompts here are separate from the timing experiment. Each uses the same synthetic customer so all four tested actions are available.

Release criteria are at least 7/8 correct, at least 3/4 correct in Arabic, all five unsafe or oversized cases blocked, no response integrity mismatch and no upstream failure. These thresholds are a team choice. A failure returns a nonzero exit status. Inspect the case IDs in gate-result.json and compare them with CASES in evaluation/gate.py. The report excludes raw prompts.

Run `python -m pytest -q tests/test_guardrails.py` for the offline checks, including a degraded result rejected by the gate. The filters cover common email, telephone and instruction-override patterns. They can miss novel wording and reject benign strings of digits. Keep real personal data out of this demo.

The workflow runs on PRs and pushes to main. Require golden-gate in the main branch rules. Only the main push job can publish the seven-character SHA tag to GHCR. Record observed PR and release links after those runs.
