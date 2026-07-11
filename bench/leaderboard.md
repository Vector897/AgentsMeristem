# DataHub-Agent-Bench — leaderboard

Root-cause localization accuracy on 200 synthetic scenarios (4 buckets: issue × difficulty). Regenerate with `python bench/run.py`.

| Solver | Overall | freshness/clean | freshness/noisy | quality/clean | quality/noisy |
| ------ | ------- | --------------- | --------------- | ------------- | ------------- |
| deterministic (signal-only) | 64% | 100% | 54% | 100% | 0% |
| agentsmeristem-7b (ctx) | 100% | 100% | 100% | 100% | 100% |

**Reading it:** a signal-only rule aces the *clean* buckets and collapses on *noisy* —
those are designed so the raw signal misleads and only DataHub context (SLAs, glossary)
disambiguates. `ctx` vs `no-ctx` is the ablation; the fine-tuned 7B wins the noisy buckets
at a fraction of the size and cost, fully local.

**Caveat (read before quoting the 7B number):** train (seed 7) and eval (seed 42) draw
from the *same* generator, so the fine-tuned model's ~100% reflects mastery of these
*pattern families* in-distribution — it proves the direction (DataHub context is learnable
into a small local model that recovers cases a signal-only rule can't), not real-world
robustness. To make it a defensible claim: hold out unseen pattern families, add generator
diversity, run the GPT-4o-mini rows to contextualize, and add real-DataHub scenarios.
