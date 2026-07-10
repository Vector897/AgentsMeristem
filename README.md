<h1 align="center">AgentsMeristem</h1>

<p align="center"><b>Infrastructure for the agent ecosystem. Any agent can use it.</b></p>

<p align="center">
AgentsMeristem gives any AI agent a <b>lineage-native root-cause sense</b> —
the shared foundation your whole agent stack roots into.
</p>

> ⚠️ Work in progress — built for the [Build with DataHub: The Agent Hackathon](https://datahub.devpost.com/) (deadline 2026-08-10). Licensed under Apache-2.0.

---

## What it is

When data breaks, an agent shouldn't guess. AgentsMeristem detects an anomaly, **traces it through the DataHub lineage graph** to the real upstream root cause, and **writes the finding back** so the next person — or the next agent — inherits it. The reasoning core is a **fine-tuned 7B model that runs local**: your data never leaves the network.

It ships in two forms:

- **A capability layer** any agent plugs into — as an **MCP tool**, a **DataHub Skill**, or a **Python SDK**.
- **A reference product** — a root-cause console you can use directly, with a landing page that demos the embed-in-your-agent flow.

## One engine, many incidents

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

## Status

Early scaffolding. See [`ROADMAP.md`](ROADMAP.md) for the plan and [`docs/interfaces.md`](docs/interfaces.md) for the interface contract. Design decisions are logged in [`DECISIONS.md`](DECISIONS.md).

## License

[Apache-2.0](LICENSE) © 2026 Vector897
