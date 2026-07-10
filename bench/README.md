# DataHub-Agent-Bench

> A reproducible benchmark for lineage-aware root-cause agents on DataHub.
> Status: **spec only** (2026-07-10). Built out in W3.

The GPU differentiator turned into a community artifact: a standard eval + leaderboard so anyone can measure whether an agent actually finds root causes — not just describes symptoms.

## Tracks

| Track | Datapack | Planted problem |
|---|---|---|
| `freshness` | nyc-taxi | 3-stage pipeline with planted freshness issues |
| `quality` | healthcare | ~55k synthetic records with planted data-quality issues |

## Metrics

| Metric | Meaning | Direction |
|---|---|---|
| `root_cause_accuracy@1` / `@3` | is the true root cause in the top-k of the returned path? | higher |
| `localization_steps` | hops / tool-calls to reach the root cause | lower |
| `writeback_validity` | is the written incident / structured property well-formed and correct? | higher |
| `ablation_gain` | accuracy delta: with vs without DataHub lineage context | higher |

## Models compared

- `gpt-4o-mini` (API baseline)
- `Qwen2.5-Coder-7B` (base, no fine-tune)
- `agentsmeristem-7b` (our fine-tuned, local via vLLM)

The ablation (`ablation_gain`) is the headline number: it reproduces the "context makes the agent go from symptom to root cause in one or two steps" story with hard data.

## Ground truth

The datapacks ship planted problems — those are the answers. A small hand-verified label set (5–10 cases per track) bootstraps the scorer in W0; expanded to full in W3.
