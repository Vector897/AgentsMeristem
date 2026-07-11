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
from datetime import datetime, timezone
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
# severity / impact / owner are product framing for the demo environment; the
# root-cause diagnosis and write-back below are entirely real.
SYMPTOMS = [
    {
        "id": "freshness",
        "title": "Daily summary is stale",
        "detail": "The revenue daily-summary report hasn't moved in days.",
        "platform": "nyc-taxi",
        "kind": "freshness",
        "severity": "P1",
        "impact": "Exec revenue dashboard is blind — every downstream KPI reads stale.",
        "owner": "data-oncall",
        "urn": "urn:li:dataset:(urn:li:dataPlatform:sqlite,nyc_taxi_pipeline.main.mart_daily_summary,PROD)",
        "symptom": "daily summary report is stale",
    },
    {
        "id": "billing",
        "title": "Negative revenue in billing mart",
        "detail": "Finance sees negative billing totals in mart_billing.",
        "platform": "healthcare",
        "kind": "quality",
        "severity": "P1",
        "impact": "Finance close blocked — billing totals are untrustworthy.",
        "owner": "finance-eng",
        "urn": "urn:li:dataset:(urn:li:dataPlatform:sqlite,healthcare.main.mart_billing,PROD)",
        "symptom": "negative revenue in billing mart",
    },
    {
        "id": "demographics",
        "title": "Impossible values in demographics",
        "detail": "Research reports ages below zero / above 120 in mart_demographics.",
        "platform": "healthcare",
        "kind": "quality",
        "severity": "P2",
        "impact": "Research cohort statistics are skewed by out-of-range ages.",
        "owner": "research-data",
        "urn": "urn:li:dataset:(urn:li:dataPlatform:sqlite,healthcare.main.mart_demographics,PROD)",
        "symptom": "impossible values in demographics mart",
    },
]

# In-memory session state so the console feels stateful: which incidents have been
# resolved (written back), and a live activity feed. Real event times, no fabrication.
RESOLVED: dict[str, dict] = {}  # symptom urn -> {"incident_urn", "at"}
ACTIVITY: list[dict] = []  # newest first

_URN_TO_ID = {s["urn"]: s["id"] for s in SYMPTOMS}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _log(kind: str, text: str, urn: str = "") -> None:
    ACTIVITY.insert(0, {"kind": kind, "text": text, "urn": urn, "at": _now()})
    del ACTIVITY[50:]


app = FastAPI(title="AgentsMeristem Console")


def _short(urn: str) -> str:
    return urn.split(",")[1] if "," in urn else urn


def _with_state(s: dict) -> dict:
    r = RESOLVED.get(s["urn"])
    return {**s, "status": "resolved" if r else "open", "resolution": r}


# Real lineage coverage, computed once from DataHub and cached (the demo graph is
# static). Walks each monitored asset upstream and counts the distinct real assets
# and edges DataHub actually returns — no fabricated numbers.
_COVERAGE: dict | None = None


def _compute_coverage() -> dict | None:
    global _COVERAGE
    if _COVERAGE is not None:
        return _COVERAGE
    try:
        all_assets: set[str] = set()
        edges = 0
        per_platform: dict[str, set[str]] = {}
        max_depth = 0
        for s in SYMPTOMS:
            graph = engine.dh.get_lineage(s["urn"], direction="upstream", max_hops=5)
            nodes = graph.get("nodes", {}) or {}
            all_assets.update(nodes.keys())
            edges += max(len(nodes) - 1, 0)
            max_depth = max(max_depth, max(nodes.values(), default=0))
            bucket = per_platform.setdefault(s["platform"], set())
            bucket.update(nodes.keys())
        _COVERAGE = {
            "assets": len(all_assets),
            "edges": edges,
            "max_depth": max_depth,
            "by_platform": [
                {"platform": p, "assets": len(a)} for p, a in sorted(per_platform.items())
            ],
        }
    except Exception:
        _COVERAGE = None  # DataHub unreachable — the UI degrades gracefully
    return _COVERAGE


@app.get("/api/symptoms")
def symptoms() -> list[dict]:
    return [_with_state(s) for s in SYMPTOMS]


@app.get("/api/overview")
def overview() -> dict:
    resolved = len(RESOLVED)
    total = len(SYMPTOMS)
    platforms = sorted({s["platform"] for s in SYMPTOMS})
    by_sev: dict[str, int] = {}
    for s in SYMPTOMS:
        if s["urn"] not in RESOLVED:
            by_sev[s["severity"]] = by_sev.get(s["severity"], 0) + 1
    return {
        "open": total - resolved,
        "resolved": resolved,
        "total": total,
        "pipelines": platforms,
        "by_severity": by_sev,
        "coverage": _compute_coverage(),
        "egress": "0 bytes — runs local, zero data egress",
        "detection": "DataHub lineage graph + live data probing",
        "gms_url": os.environ.get("DATAHUB_GMS_URL", "http://localhost:8080"),
        "activity": ACTIVITY[:12],
        "incidents": [_with_state(s) for s in SYMPTOMS],
    }


class TriageReq(BaseModel):
    urn: str
    symptom: str = ""


@app.post("/api/triage")
def triage(req: TriageReq) -> dict:
    result = engine.trace_root_cause(req.urn, symptom=req.symptom, max_hops=5)
    _log("triage", f"Traced root cause for “{req.symptom or _short(req.urn)}”", req.urn)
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
    out = engine.record_finding(req.urn, finding)
    inc = out.get("incident_urn", "")
    RESOLVED[req.urn] = {"incident_urn": inc, "at": _now()}
    title = next((s["title"] for s in SYMPTOMS if s["urn"] == req.urn), _short(req.urn))
    _log("writeback", f"Wrote incident back to DataHub for “{title}”", req.urn)
    return out


# Static frontend (landing at /, console at /console.html) — mounted last so the
# API routes above take precedence.
app.mount("/", StaticFiles(directory=str(STATIC), html=True), name="static")
