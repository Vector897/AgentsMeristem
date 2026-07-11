"""Build benchmark scenarios from the LIVE DataHub + real warehouse data.

Same format as the synthetic scenarios (scenarios.py), but the lineage comes from the
running DataHub and the per-stage signals come from probing the actual SQLite files.
Ground truth = the issue planted in the static-assets datasets. A small real-data set
(n≈3) to sanity-check that the approach isn't only solving its own synthetic patterns.

Usage:
  python bench/real_scenarios.py          # build + score deterministic (+ qwen if BENCH_LLM=1)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from agentsmeristem import RootCauseEngine
from agentsmeristem.probes import SqliteProbe, SqliteQualityProbe, parse_dataset_name

sys.path.insert(0, str(Path(__file__).parent))
from solvers import DeterministicSolver, LLMSolver  # noqa: E402

GMS = os.environ.get("DATAHUB_GMS_URL", "http://localhost:8080")
_ASSETS = Path(__file__).resolve().parent.parent.parent / "static-assets" / "datasets"
_DBS = {
    "nyc_taxi_pipeline": str(_ASSETS / "nyc-taxi" / "nyc_taxi_pipeline.db"),
    "healthcare": str(_ASSETS / "healthcare" / "healthcare.db"),
}


def _u(platform: str, name: str) -> str:
    return f"urn:li:dataset:(urn:li:dataPlatform:{platform},{name},PROD)"


# (symptom urn, issue, planted root cause name, symptom_defect)
REAL = [
    (_u("sqlite", "nyc_taxi_pipeline.main.mart_daily_summary"), "freshness", "nyc_taxi_pipeline.main.staging_trips", None),
    (_u("sqlite", "healthcare.main.mart_billing"), "quality", "healthcare.main.raw_patients", "negative billing amount"),
    (_u("sqlite", "healthcare.main.mart_demographics"), "quality", "healthcare.main.raw_patients", "invalid age"),
]


def build_real_scenarios() -> list[dict]:
    engine = RootCauseEngine(GMS, probe=SqliteProbe(_DBS), quality_probe=SqliteQualityProbe(_DBS))
    out: list[dict] = []
    for i, (symptom_urn, issue, root_name, defect) in enumerate(REAL):
        graph = engine.dh.get_lineage(symptom_urn, direction="upstream", max_hops=5)
        hops = graph["nodes"]  # 0 = symptom; larger = upstream
        max_hop = max(hops.values())
        # remap so hop 0 = source (matches the synthetic convention)
        stages = []
        for urn, h in sorted(hops.items(), key=lambda kv: -kv[1]):
            src_hop = max_hop - h
            upstream = [u for u, uh in hops.items() if uh == h + 1]  # its upstream in live graph
            name = urn.split(",")[1] if "," in urn else urn
            if issue == "freshness":
                ts = engine.probe.max_timestamp(urn)
                signal = {"max_ts": (ts or {}).get("max", "")}
                stages.append({"urn": urn, "name": name, "hop": src_hop, "upstream": upstream, "sla": "daily", "signal": signal})
            else:
                defects = engine.quality_probe.scan(urn)
                stages.append({"urn": urn, "name": name, "hop": src_hop, "upstream": upstream, "signal": {"defects": defects, "total": defects[0]["total"] if defects else 0}})
        root_urn = next(u for u in hops if (u.split(",")[1] if "," in u else u) == root_name)
        sc = {
            "id": f"real-{i:02d}",
            "issue": issue,
            "difficulty": "real",
            "symptom_urn": symptom_urn,
            "root_cause_urn": root_urn,
            "stages": stages,
            "glossary": [],
        }
        if defect:
            sc["symptom_defect"] = defect
        out.append(sc)
    return out


def main() -> None:
    scs = build_real_scenarios()
    solvers = [DeterministicSolver()]
    if os.environ.get("BENCH_LLM"):
        solvers.append(LLMSolver(os.environ.get("BENCH_MODEL", "gpt-4o-mini"), with_context=True))

    print(f"{len(scs)} real scenarios from live DataHub + warehouse data\n")
    for s in solvers:
        correct = 0
        print(f"[{s.name}]")
        for sc in scs:
            pred = s.solve(sc)
            ok = pred == sc["root_cause_urn"]
            correct += ok
            print(f"  {sc['id']} ({sc['issue']}): {'OK ' if ok else 'MISS'} -> {pred.split(',')[1] if ',' in pred else pred}")
        print(f"  accuracy: {correct}/{len(scs)}\n")


if __name__ == "__main__":
    main()
