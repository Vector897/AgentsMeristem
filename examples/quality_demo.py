#!/usr/bin/env python3
"""End-to-end data-quality demo on the healthcare forking pipeline.

Story: quality defects are planted in raw_patients and propagate through staging into
two marts. The fork is the point — negative billing hits mart_billing; invalid ages hit
mart_demographics. AgentsMeristem traces each symptom to the *right* defect at its
origin (selective, not a blanket halt) and writes an incident back.

Prereqs:
  - DataHub quickstart up, healthcare loaded (scripts/load-dataset.sh .../datasets/healthcare)
  - healthcare.db available locally (from datahub-project/static-assets)

Run:
  MERISTEM_DB=/path/to/healthcare.db python examples/quality_demo.py
"""
from __future__ import annotations

import os

from agentsmeristem import RootCauseEngine
from agentsmeristem.probes import SqliteQualityProbe

GMS = os.environ.get("DATAHUB_GMS_URL", "http://localhost:8080")
DB = os.environ.get("MERISTEM_DB", "healthcare.db")


def urn(table: str) -> str:
    return f"urn:li:dataset:(urn:li:dataPlatform:sqlite,healthcare.main.{table},PROD)"


def _short(u: str) -> str:
    return u.split(",")[1] if "," in u else u


def main() -> None:
    engine = RootCauseEngine(GMS, quality_probe=SqliteQualityProbe({"healthcare": DB}))

    for mart, symptom in [
        ("mart_billing", "negative revenue in the billing mart"),
        ("mart_demographics", "impossible values in the demographics mart"),
    ]:
        print(f"Symptom: {symptom}")
        r = engine.trace_root_cause(urn(mart), symptom=symptom, max_hops=5)
        print(f"  status:     {r['status']}")
        print(f"  root cause: {_short(r['root_cause_urn'])}")
        print(f"  action:     {r['suggested_action']}")
        print("  evidence (per stage):")
        for ev in r["evidence"]:
            print(f"    - {_short(ev['asset_urn'])}: {ev['detail']}")

        if r["status"] == "diagnosed":
            w = engine.record_finding(
                urn(mart),
                {
                    "root_cause_urn": r["root_cause_urn"],
                    "verdict": r["suggested_action"],
                    "confidence": r["confidence"],
                    "evidence": r["evidence"],
                    "incident_type": "FIELD",
                },
            )
            print(f"  incident raised: {w['incident_urn']}")
        print()


if __name__ == "__main__":
    main()
