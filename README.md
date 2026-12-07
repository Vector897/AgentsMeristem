<p align="center"><img src="Logo.png" alt="AgentsMeristem" width="150"></p>

<h1 align="center">AgentsMeristem</h1>

<p align="center"><b>Infrastructure for the agent ecosystem. Any agent can use it.</b></p>

<p align="center">
AgentsMeristem gives any AI agent a <b>lineage-native root-cause sense</b> —
the shared foundation your whole agent stack roots into.
</p>

[![tests](https://github.com/Vector897/AgentsMeristem/actions/workflows/tests.yml/badge.svg)](https://github.com/Vector897/AgentsMeristem/actions/workflows/tests.yml)

> Licensed under Apache-2.0 · Runs local, zero data egress

---

## At a glance

| | |
|---|---|
| **Problem** | When a dashboard goes stale or a column goes bad, the symptom shows up far downstream of the cause, and data catalogs only see metadata, not the data itself. |
| **Approach** | Walk the DataHub lineage graph upstream from the symptom, query the actual tables at each stage, and write the diagnosis back to DataHub as an incident. |
| **Evidence** | Unit tests in [`tests/`](tests/) run in CI · runnable examples against a live DataHub in [`examples/`](examples/) · benchmark in [`bench/`](bench/) |

## What it is

When data breaks, an agent shouldn't guess. AgentsMeristem detects an anomaly, **traces it through the DataHub lineage graph** to the real upstream root cause, and **writes the finding back** so the next person — or the next agent — inherits it. Root-cause localization in the engine is deterministic: lineage traversal plus data probes (freshness lag between stages, data-quality checks). A **fine-tuned 7B model that runs locally** handles the cases where the raw signals mislead and DataHub context is needed; it is evaluated in [`bench/`](bench/) and trained in [`training/`](training/), and is not yet called by the engine.

It ships in two forms:

- **A capability layer** any agent plugs into — as an **MCP tool**, a **DataHub Skill**, or a **Python SDK**.
- **A reference product** — a root-cause console you can use directly, with a landing page that demos the embed-in-your-agent flow.

## Architecture

<p align="center"><img src="Architecture.png" alt="AgentsMeristem architecture" width="760"></p>

## One engine, many incidents

<p align="center"><img src="six_scenarios.png" alt="One engine, six data-incident scenarios" width="760"></p>

The same lineage-reasoning core, triggered by different signals:

| Scenario | Question it answers | Demo datapack |
|---|---|---|
| Freshness incident | "The report went stale — which upstream job is stuck?" | nyc-taxi |
| Quality collapse | "A column went null — which change introduced it?" | healthcare |
| Schema drift | "Who breaks if I edit this column?" | ecommerce |
| PII spread | "Where did this sensitive field flow downstream?" | healthcare |
| Cost attribution | "What is the source of this costly query?" | extension |
| Compliance provenance | "Prove this model's training data is clean." | extension |

> Three vignettes, one capability:
> *3 a.m., an on-call engineer* stares at an empty revenue dashboard — AgentsMeristem walks the lineage and answers in seconds: "the upstream Airflow job failed last night."
> *Tuesday afternoon, an analyst* wants to drop a column — it checks forward lineage first: "don't — three dashboards and an ML feature still read it."
> *Quarter-end, a compliance lead* needs provenance — it traces back to source and produces an auditable trail.

## Open-source contribution

We gave the DataHub-native baseline of this workflow back to the community as a new
skill, **`datahub-triage`**, in the official skills registry:
[datahub-project/datahub-skills#32](https://github.com/datahub-project/datahub-skills/pull/32).
It localizes a failure using catalog-level signals (lineage, health, assertions,
incidents); AgentsMeristem extends it by probing the actual warehouse data for the
issues that are invisible in metadata. See [`packages/agentsmeristem-skill/`](packages/agentsmeristem-skill/).

## Status

Working end-to-end on real data. Two scenarios run against a live DataHub:

- **Freshness** ([`examples/freshness_demo.py`](examples/freshness_demo.py)) — a stale mart is localized to the staging stage that lags its source, then an incident is written back.
- **Data quality** ([`examples/quality_demo.py`](examples/quality_demo.py)) — a bad mart is localized to the origin defect, selectively (a billing symptom → the billing defect, not an unrelated one).
- **Any agent, via MCP** ([`examples/mcp_client_check.py`](examples/mcp_client_check.py)) — the same tools driven over the MCP protocol.

### Tests

```bash
pip install httpx pytest
pytest tests -q
```

The tests replace DataHub with an in-memory fake and use temporary SQLite tables, so they need no running services.

## Limitations

- Freshness and data-quality root cause are diagnosed end to end. Impact analysis and provenance return lineage results only. PII spread and cost attribution are not implemented yet.
- The benchmark is synthetic. The fine-tuned 7B scores 100% on held-out patterns, but the glossary text in those scenarios often names the culprit, so this shows that context helps, not that the model reasons through hard cases. See [`bench/leaderboard_holdout.md`](bench/leaderboard_holdout.md).
- Only SQLite is supported as a warehouse probe. Snowflake and BigQuery probes are not written yet.

## License

[Apache-2.0](LICENSE) © 2026 Vector897
