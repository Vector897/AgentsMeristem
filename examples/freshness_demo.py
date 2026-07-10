#!/usr/bin/env python3
"""End-to-end freshness demo on the nyc-taxi planted-staleness pipeline.

Story: the daily-summary report went stale. The staleness is invisible in DataHub
metadata (every stage reads "ingested now") — you can only catch it by querying the
data's own timestamps. AgentsMeristem walks the lineage, probes each stage's max
timestamp, localizes the broken stage, and writes an incident back to DataHub.

Prereqs:
  - DataHub quickstart up (GMS on :8080)
  - nyc_taxi_pipeline loaded (bash scripts/load-dataset.sh <static-assets>/datasets/nyc-taxi)
  - the nyc_taxi_pipeline.db file available locally (from datahub-project/static-assets)

Run:
  MERISTEM_DB=/path/to/nyc_taxi_pipeline.db python examples/freshness_demo.py
"""
from __future__ import annotations

import os

from agentsmeristem import RootCauseEngine
from agentsmeristem.probes import SqliteProbe

GMS = os.environ.get("DATAHUB_GMS_URL", "http://localhost:8080")
DB = os.environ.get("MERISTEM_DB", "nyc_taxi_pipeline.db")
MART = (
    "urn:li:dataset:(urn:li:dataPlatform:sqlite,"
    "nyc_taxi_pipeline.main.mart_daily_summary,PROD)"
)


def main() -> None:
    engine = RootCauseEngine(GMS, probe=SqliteProbe({"nyc_taxi_pipeline": DB}))

    print("Symptom: the daily-summary report is stale.\n")
    r = engine.trace_root_cause(MART, symptom="daily summary report is stale", max_hops=5)

    print(f"  status:     {r['status']}")
    print(f"  root cause: {_short(r['root_cause_urn'])}")
    print(f"  confidence: {r['confidence']:.2f}")
    print(f"  action:     {r['suggested_action']}")
    print("  evidence:")
    for ev in r["evidence"]:
        print(f"    - {_short(ev['asset_urn'])}: {ev['detail']}")

    if r["status"] == "diagnosed":
        print("\nWriting the finding back to DataHub ...")
        w = engine.record_finding(
            MART,
            {
                "root_cause_urn": r["root_cause_urn"],
                "verdict": r["suggested_action"],
                "confidence": r["confidence"],
                "evidence": r["evidence"],
                "incident_type": "FRESHNESS",
            },
        )
        print(f"  incident raised: {w['incident_urn']}")


def _short(urn: str) -> str:
    return urn.split(",")[1] if "," in urn else urn


if __name__ == "__main__":
    main()
