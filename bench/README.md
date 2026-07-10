# DataHub-Agent-Bench

A reproducible benchmark for **lineage-aware root-cause localization**. Given a pipeline's
lineage, per-stage signals, and DataHub context, a solver must name the single stage that
is the root cause of a downstream symptom. It's the GPU-adjacent community artifact: an
open eval + leaderboard anyone can run to measure whether an agent actually *finds* root
causes — not just describes symptoms.

## Design

200 synthetic scenarios in 4 buckets — `{freshness, quality} × {clean, noisy}`:

- **clean** — the raw signal points straight at the root. A signal-only rule solves it.
- **noisy** — the raw signal is **misleading**; only DataHub context disambiguates:
  - _freshness/noisy_ — a distractor stage has a larger raw lag, but its **SLA is weekly**,
    so that lag is within spec; the real culprit is a daily-SLA stage with a smaller lag.
  - _quality/noisy_ — the symptom is a **derived** defect at the mart (negative
    `length_of_stay`); the glossary says it comes from **swapped dates at the source** — a
    different column upstream. Signal-only blames the mart; context traces it to raw.

Scenarios are pure data (no live DataHub needed). The generator is seeded for
reproducibility; train (seed 7) and eval (seed 42) are disjoint.

## Run

```bash
python bench/run.py                                    # deterministic baseline (below)
BENCH_LLM=1 OPENAI_API_KEY=sk-... python bench/run.py  # + GPT-4o-mini (no-ctx / ctx)
BENCH_LOCAL_URL=http://localhost:8000/v1 python bench/run.py   # + local fine-tuned 7B (vLLM)
```

Outputs `leaderboard.md` and `results.jsonl`.

## Solvers

| Solver                        | What it is                                                        |
| ----------------------------- | ----------------------------------------------------------------- |
| `deterministic (signal-only)` | AgentsMeristem's boundary rule with no context — the baseline      |
| `gpt-4o-mini (no-ctx / ctx)`  | API model; the two rows are the **context ablation**              |
| `agentsmeristem-7b (ctx)`     | the fine-tuned local model (see `training/`) — cheaper, zero-egress |

## Current result (deterministic baseline)

See `leaderboard.md`. The signal-only rule scores **100% on clean, 54% on freshness/noisy,
0% on quality/noisy** — a clean picture of exactly where context (and a model that uses it)
is required. Those noisy buckets are the headroom the fine-tuned 7B is built to close.
