# How to run AgentsMeristem

Five ways to use it, from "just see the demo" to "train the model". Each section stands
alone; do §1–§2 once, then any of §3–§7.

Prereqs: **Docker**, **Python 3.11+**. (The console has no build step — no Node needed.)
On Windows, run all DataHub CLI / ingestion inside a Linux container (a drive-letter bug
in the DataHub file source — the scripts below already do this).

---

## 1. Bring up DataHub + load the demo data

```bash
pip install acryl-datahub

# start DataHub (UI :9002, GMS :8080). If you already run MySQL on 3306:
DATAHUB_MAPPED_MYSQL_PORT=3316 datahub docker quickstart
#   (if the CLI hardcodes 3306, edit ~/.datahub/quickstart/docker-compose.yml:
#    the mysql service `published: '3306'` -> '3316', then
#    docker compose --profile quickstart -f ~/.datahub/quickstart/docker-compose.yml up -d)

# cross-platform lineage sample
datahub datapack load showcase-ecommerce --force

# the freshness + quality demo datasets (from datahub-project/static-assets):
git clone --depth 1 --filter=blob:none --no-checkout https://github.com/datahub-project/static-assets.git
cd static-assets && git sparse-checkout set datasets/nyc-taxi datasets/healthcare && git checkout main && cd ..
bash scripts/load-dataset.sh $(pwd)/static-assets/datasets/nyc-taxi
bash scripts/load-dataset.sh $(pwd)/static-assets/datasets/healthcare
```

> `scripts/load-dataset.sh` loads via a `python:3.11-slim` container (dodges the Windows
> drive-letter bug, pulls the `sqlalchemy` plugin, reaches the host GMS). If `add_lineage`
> reports "No datasets found", wait for indexing and re-run it — see `lab/notes/W0-findings.md`.

## 2. Install the packages

```bash
pip install -e packages/agentsmeristem -e packages/agentsmeristem-mcp
```

Point the freshness/quality probes at the SQLite files (defaults to a sibling
`static-assets/` checkout, or set explicitly):

```bash
export MERISTEM_SQLITE_DBS="nyc_taxi_pipeline=$(pwd)/static-assets/datasets/nyc-taxi/nyc_taxi_pipeline.db;healthcare=$(pwd)/static-assets/datasets/healthcare/healthcare.db"
```

---

## 3. Run the console (the product) — Face A

```bash
pip install -r console/requirements.txt
python -m uvicorn console.app:app --port 8077
# open http://localhost:8077  ->  "Open the console"  ->  pick a symptom
```

Pick a symptom → it walks the lineage, localizes the broken stage, and the
**"Write incident back to DataHub"** button raises a real incident (check it in the
DataHub UI at :9002).

## 4. Embed in any agent (MCP) — Face B

Add this block to Claude Desktop / Cursor / Cline / Goose:

```json
{
  "mcpServers": {
    "agentsmeristem": {
      "command": "agentsmeristem-mcp",
      "env": {
        "DATAHUB_GMS_URL": "http://localhost:8080",
        "MERISTEM_SQLITE_DBS": "nyc_taxi_pipeline=/abs/path/nyc_taxi_pipeline.db;healthcare=/abs/path/healthcare.db"
      }
    }
  }
}
```

The agent now has four tools: `trace_root_cause`, `assess_impact`, `trace_provenance`,
`record_finding`. Verify without a GUI: `python examples/mcp_client_check.py`.

## 5. CLI / SDK examples

```bash
MERISTEM_DB=static-assets/datasets/nyc-taxi/nyc_taxi_pipeline.db python examples/freshness_demo.py
MERISTEM_DB=static-assets/datasets/healthcare/healthcare.db      python examples/quality_demo.py
```

```python
from agentsmeristem import RootCauseEngine
from agentsmeristem.probes import SqliteProbe
eng = RootCauseEngine("http://localhost:8080", probe=SqliteProbe({"nyc_taxi_pipeline": "/abs/path.db"}))
print(eng.trace_root_cause("urn:li:dataset:(...mart_daily_summary...)", "report is stale"))
```

---

## 6. Run the benchmark

```bash
python bench/run.py                                              # deterministic baseline
BENCH_LLM=1 OPENAI_API_KEY=sk-... python bench/run.py            # + GPT-4o-mini (ablation)
BENCH_LOCAL_URL=http://localhost:8000/v1 python bench/run.py     # + local fine-tuned 7B
# writes bench/leaderboard.md
```

## 7. Fine-tune the metadata-aware 7B (GPU)

```bash
python training/make_dataset.py --n 4000 --out training/data      # SFT data
python training/train_lora.py --data training/data --out training/out/agentsmeristem-7b
python training/eval_cluster.py --adapter training/out/agentsmeristem-7b   # scores + appends leaderboard
```

On a SLURM cluster: `sbatch training/train.sbatch` (does all three). See `training/README.md`.

---

## The 3-minute demo path

1. §3 console open → click **"Daily summary is stale"** → it localizes `staging_trips`
   (9 days behind its source) → click **write-back** → show the incident in DataHub UI.
2. Click **"Negative revenue in billing mart"** → localizes `raw_patients`, selectively.
3. `python examples/mcp_client_check.py` → same capability, driven over MCP ("any agent").
4. `bench/leaderboard.md` → the fine-tuned 7B recovers the noisy buckets a signal-only
   rule can't, locally, at 1/100th the size.
