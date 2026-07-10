# DataHub-Agent-Bench — leaderboard

Root-cause localization accuracy on 200 synthetic scenarios (4 buckets: issue × difficulty). Regenerate with `python bench/run.py`.

| Solver | Overall | freshness/clean | freshness/noisy | quality/clean | quality/noisy |
| ------ | ------- | --------------- | --------------- | ------------- | ------------- |
| deterministic (signal-only) | 64% | 100% | 54% | 100% | 0% |

**Reading it:** a signal-only rule aces the *clean* buckets and collapses on *noisy* —
those are designed so the raw signal misleads and only DataHub context (SLAs, glossary)
disambiguates. `ctx` vs `no-ctx` is the ablation; the fine-tuned 7B is meant to win the
noisy buckets at a fraction of the size and cost, fully local.
