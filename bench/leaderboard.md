# DataHub-Agent-Bench — leaderboard

Root-cause localization accuracy on 200 synthetic scenarios (4 buckets: issue × difficulty). Regenerate with `python bench/run.py`.

| Solver | Overall | freshness/clean | freshness/noisy | quality/clean | quality/noisy |
| ------ | ------- | --------------- | --------------- | ------------- | ------------- |
| qwen3.7-plus (ctx) | 82% | 84% | 74% | 84% | 84% |
| qwen3.7-plus (no-ctx) | 81% | 100% | 24% | 100% | 100% |
| deterministic (signal-only) | 64% | 100% | 54% | 100% | 0% |
| agentsmeristem-7b (ctx) | 100% | 100% | 100% | 100% | 100% |

**Reading it, honestly:** the signal-only rule structurally can't do noisy quality (0%).
A strong zero-shot API model (qwen3.7-plus) lands ~81–82% either way — DataHub context
lifts the hard freshness cases (24% → 74%) but *distracts it on the easy ones* (clean drops
100% → 84%), so context is **not a free lunch** for a general model. Our fine-tuned local 7B
scores 100% — but that is the **in-distribution fine-tuning advantage** (it was trained on
this distribution), not "a small model out-reasoning a big one." See the caveat.

**Caveat (read before quoting the 7B number):** train (seed 7) and eval (seed 42) draw from
the *same* generator, and its glossary is explicit — so the fine-tuned model's 100% reflects
mastery of these *pattern families* in-distribution, not real-world robustness. What's solid:
(1) the signal-only floor on noisy quality (0%), (2) that context is necessary but not
sufficient for a zero-shot model, and (3) that fine-tuning distills the task into a small,
local, zero-egress model. To harden: hold out unseen pattern families (see
`leaderboard_holdout.md`), give the glossary only the *rule* (not the named culprit), and add
more real-DataHub scenarios (`real_scenarios.py`).
