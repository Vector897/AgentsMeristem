"""AgentsMeristem Console — the Face A reference product.

A FastAPI backend over the RootCauseEngine + a self-contained frontend. A data
on-call user picks a symptom, watches the agent walk the lineage and localize the
broken stage, and writes the finding back to DataHub with one click.

Run:  python -m uvicorn console.app:app --port 8077
Config (optional): MERISTEM_SQLITE_DBS="instance=path;instance2=path2"
                   DATAHUB_GMS_URL (default http://localhost:8080)
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agentsmeristem import RootCauseEngine
from agentsmeristem.probes import SqliteProbe, SqliteQualityProbe

STATIC = Path(__file__).parent / "static"
# Default the demo databases to a sibling static-assets checkout, env can override.
_ASSETS = Path(__file__).resolve().parent.parent.parent / "static-assets" / "datasets"
_DEFAULT_DBS = {
    "nyc_taxi_pipeline": str(_ASSETS / "nyc-taxi" / "nyc_taxi_pipeline.db"),
    "healthcare": str(_ASSETS / "healthcare" / "healthcare.db"),
}


def _db_paths() -> dict[str, str]:
    spec = os.environ.get("MERISTEM_SQLITE_DBS", "").strip()
    if not spec:
        return _DEFAULT_DBS
    paths: dict[str, str] = {}
    for pair in spec.split(";"):
        if "=" in pair:
            inst, path = pair.split("=", 1)
            paths[inst.strip()] = path.strip()
    return paths


_paths = _db_paths()
engine = RootCauseEngine(
    gms_url=os.environ.get("DATAHUB_GMS_URL", "http://localhost:8080"),
    probe=SqliteProbe(_paths) if _paths else None,
    quality_probe=SqliteQualityProbe(_paths) if _paths else None,
)

# The on-call inbox: symptoms a user would be paged about (the loaded demo marts).
SYMPTOMS = [
    {
        "id": "freshness",
        "title": "Daily summary is stale",
        "detail": "The revenue daily-summary report hasn't moved in days.",
        "platform": "nyc-taxi",
        "kind": "freshness",
        "urn": "urn:li:dataset:(urn:li:dataPlatform:sqlite,nyc_taxi_pipeline.main.mart_daily_summary,PROD)",
        "symptom": "daily summary report is stale",
    },
    {
        "id": "billing",
        "title": "Negative revenue in billing mart",
        "detail": "Finance sees negative billing totals in mart_billing.",
        "platform": "healthcare",
        "kind": "quality",
        "urn": "urn:li:dataset:(urn:li:dataPlatform:sqlite,healthcare.main.mart_billing,PROD)",
        "symptom": "negative revenue in billing mart",
    },
    {
        "id": "demographics",
        "title": "Impossible values in demographics",
        "detail": "Research reports ages below zero / above 120 in mart_demographics.",
        "platform": "healthcare",
        "kind": "quality",
        "urn": "urn:li:dataset:(urn:li:dataPlatform:sqlite,healthcare.main.mart_demographics,PROD)",
        "symptom": "impossible values in demographics mart",
    },
]

app = FastAPI(title="AgentsMeristem Console")


def _short(urn: str) -> str:
    return urn.split(",")[1] if "," in urn else urn


@app.get("/api/symptoms")
def symptoms() -> list[dict]:
    return SYMPTOMS


class TriageReq(BaseModel):
    urn: str
    symptom: str = ""


@app.post("/api/triage")
def triage(req: TriageReq) -> dict:
    result = engine.trace_root_cause(req.urn, symptom=req.symptom, max_hops=5)
    graph = engine.dh.get_lineage(req.urn, direction="upstream", max_hops=5)
    hops = graph["nodes"]
    root = result.get("root_cause_urn") or ""
    root_hop = hops.get(root)

    # Prefer the diagnosed signal for each stage (from the engine's evidence), so a
    # quality symptom shows the defect and a freshness symptom shows the timestamp.
    ev_map: dict[str, str] = {}
    for ev in result.get("evidence", []):
        ev_map.setdefault(ev.get("asset_urn", ""), ev.get("detail", ""))

    stages = []
    for urn, hop in sorted(hops.items(), key=lambda kv: kv[1]):
        signal = ev_map.get(urn, "")
        if not signal and engine.probe is not None:
            ts = engine.probe.max_timestamp(urn)
            if ts:
                signal = f"latest data: {ts['max']}"
        if not signal and engine.quality_probe is not None:
            defects = engine.quality_probe.scan(urn)
            if defects:
                signal = "; ".join(f"{d['matched']:,} × {d['label']}" for d in defects)
        if not signal:
            signal = "healthy — no defect signal"
        if urn == root:
            verdict = "root"
        elif root_hop is not None and hop < root_hop:
            verdict = "carrying"
        else:
            verdict = "healthy"
        stages.append(
            {"urn": urn, "name": _short(urn), "hop": hop, "verdict": verdict, "signal": signal}
        )

    return {**result, "stages": stages, "root_name": _short(root) if root else ""}


class WriteReq(BaseModel):
    urn: str
    root_cause_urn: str = ""
    verdict: str = ""
    confidence: float = 0.0
    incident_type: str = "CUSTOM"
    evidence: list = []


@app.post("/api/writeback")
def writeback(req: WriteReq) -> dict:
    finding = {
        "root_cause_urn": req.root_cause_urn,
        "verdict": req.verdict,
        "confidence": req.confidence,
        "evidence": req.evidence,
        "incident_type": req.incident_type,
    }
    return engine.record_finding(req.urn, finding)


# Static frontend (landing at /, console at /console.html) — mounted last so the
# API routes above take precedence.
app.mount("/", StaticFiles(directory=str(STATIC), html=True), name="static")
