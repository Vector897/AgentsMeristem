# Console (Face A)

The reference product: a root-cause console over the DataHub lineage graph. A data
on-call user picks a symptom, watches the agent walk the lineage and localize the
broken stage, and writes the finding back to DataHub with one click.

FastAPI backend over `RootCauseEngine` + a self-contained single-page frontend (no
build step; vanilla JS with two vendored libraries in `static/vendor/` —
[Cytoscape.js](https://github.com/cytoscape/cytoscape.js) for the lineage graph and
[Lucide](https://github.com/lucide-icons/lucide) icons, both MIT/ISC, loaded locally
so the demo needs no network). The landing page also showcases the "embed in any
agent" (MCP) path — the console is one way to use the capability; any agent is another.

The console is a small product shell:

- **Overview** — reliability KPIs, the incident queue, a live activity feed, and how
  it localizes a cause.
- **Incidents** — a triage table; open one to run `trace_root_cause` and see the
  lineage graph with the broken stage highlighted, the diagnosis, evidence, and the
  write-back.
- **Lineage** — pick a monitored asset to walk its upstream graph.
- **Connect an agent** — the MCP config block and the four tools any agent inherits.

## Run

```bash
# from the repo root, with DataHub up and the demo datasets loaded:
pip install -r console/requirements.txt
pip install -e packages/agentsmeristem
python -m uvicorn console.app:app --port 8077
# open http://localhost:8077
```

Config (optional):

- `DATAHUB_GMS_URL` — default `http://localhost:8080`
- `MERISTEM_SQLITE_DBS` — `"instance=path;instance2=path2"`; defaults to a sibling
  `static-assets/datasets` checkout (nyc_taxi_pipeline, healthcare).

## Endpoints

| Method | Path             | Purpose                                            |
| ------ | ---------------- | -------------------------------------------------- |
| GET    | `/`              | Landing page (hero + the three ways to use it)     |
| GET    | `/console.html`  | The root-cause console (SPA)                        |
| GET    | `/api/overview`  | Dashboard KPIs, incident queue, live activity feed |
| GET    | `/api/symptoms`  | The on-call inbox (demo marts) + open/resolved state |
| POST   | `/api/triage`    | Run `trace_root_cause`; returns the diagnosed chain |
| POST   | `/api/writeback` | `record_finding` → raises a DataHub incident        |

## What it demonstrates

- **Freshness** (`mart_daily_summary`) → localizes `staging_trips` (lags its source).
- **Quality** (`mart_billing`, `mart_demographics`) → localizes `raw_patients`,
  selectively (a billing symptom surfaces the billing defect, not an unrelated one).
- **Write-back** — the finding becomes a real incident on the asset in DataHub.
