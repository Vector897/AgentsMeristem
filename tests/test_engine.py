"""Unit tests for the root-cause engine. No DataHub server needed: the DataHub
client is replaced by an in-memory fake, and the warehouse is a temporary SQLite file."""
from __future__ import annotations

import sqlite3

import pytest

from agentsmeristem import RootCauseEngine
from agentsmeristem.probes import SqliteProbe, SqliteQualityProbe, parse_dataset_name


def urn(table: str, instance: str = "demo") -> str:
    return f"urn:li:dataset:(urn:li:dataPlatform:sqlite,{instance}.main.{table},PROD)"


RAW, STAGING, MART = urn("raw_patients"), urn("staging_patients"), urn("mart_billing")

# mart_billing <- staging_patients <- raw_patients ; edges are (downstream, upstream)
UPSTREAM_GRAPH = {
    "nodes": {MART: 0, STAGING: 1, RAW: 2},
    "edges": [(MART, STAGING), (STAGING, RAW)],
}


class FakeDataHub:
    def __init__(self, graph: dict) -> None:
        self.graph = graph
        self.incidents: list[dict] = []

    def get_lineage(self, target_urn: str, direction: str = "upstream", max_hops: int = 10) -> dict:
        return self.graph

    def raise_incident(self, **kwargs) -> str:
        self.incidents.append(kwargs)
        return "urn:li:incident:test-1"


def make_engine(graph: dict = UPSTREAM_GRAPH, **kwargs) -> tuple[RootCauseEngine, FakeDataHub]:
    engine = RootCauseEngine(**kwargs)
    engine.dh = FakeDataHub(graph)
    return engine, engine.dh


class FakeFreshnessProbe:
    def __init__(self, latest: dict[str, str]) -> None:
        self.latest = latest

    def max_timestamp(self, u: str) -> dict | None:
        return {"column": "trip_date", "max": self.latest[u]} if u in self.latest else None


def test_parse_dataset_name():
    assert parse_dataset_name(RAW) == ("demo", "raw_patients")
    assert parse_dataset_name("not-a-urn") is None


def test_without_probes_returns_lineage_only():
    engine, _ = make_engine()
    result = engine.trace_root_cause(MART, "billing looks wrong")
    assert result["status"] == "lineage_only"
    assert result["root_cause_urn"] == ""
    assert result["lineage_path"] == [RAW, STAGING, MART]  # deepest upstream first


def test_freshness_blames_the_stage_that_lags_its_upstream():
    probe = FakeFreshnessProbe({RAW: "2026-01-10", STAGING: "2026-01-03", MART: "2026-01-03"})
    engine, _ = make_engine(probe=probe)
    result = engine.trace_root_cause(MART, "dashboard is stale")
    assert result["status"] == "diagnosed"
    assert result["incident_type"] == "FRESHNESS"
    assert result["root_cause_urn"] == STAGING  # staging failed to pull raw's newest data
    assert "7 days" in result["suggested_action"]
    assert 0 < result["confidence"] <= 0.95


def test_freshness_with_no_lag_falls_back_to_lineage_only():
    probe = FakeFreshnessProbe({RAW: "2026-01-10", STAGING: "2026-01-10", MART: "2026-01-10"})
    engine, _ = make_engine(probe=probe)
    assert engine.trace_root_cause(MART, "stale?")["status"] == "lineage_only"


@pytest.fixture
def warehouse(tmp_path):
    """raw has two defects (negative billing, invalid age); only billing reaches the mart."""
    db = tmp_path / "demo.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE raw_patients (name TEXT, age INTEGER, billing_amount REAL)")
    conn.executemany(
        "INSERT INTO raw_patients VALUES (?, ?, ?)",
        [("a", 30, 10.0), ("b", 150, -5.0), ("c", -1, -7.0), ("d", 40, 12.0)],
    )
    conn.execute("CREATE TABLE staging_patients AS SELECT name, billing_amount FROM raw_patients")
    conn.execute("CREATE TABLE mart_billing AS SELECT billing_amount FROM staging_patients")
    conn.commit()
    conn.close()
    return {"demo": str(db)}


def test_quality_probe_reports_only_firing_checks(warehouse):
    probe = SqliteQualityProbe(warehouse)
    labels = {d["label"]: d["matched"] for d in probe.scan(RAW)}
    assert labels == {"negative billing amount": 2, "invalid age": 2}
    assert [d["label"] for d in probe.scan(MART)] == ["negative billing amount"]


def test_quality_root_cause_is_deepest_stage_with_the_symptom_defect(warehouse):
    engine, _ = make_engine(quality_probe=SqliteQualityProbe(warehouse))
    result = engine.trace_root_cause(MART, "negative invoices")
    assert result["status"] == "diagnosed"
    assert result["incident_type"] == "FIELD"
    assert result["root_cause_urn"] == RAW
    # the age defect never reaches the billing mart, so it must not be blamed
    assert "negative billing amount" in result["suggested_action"]
    assert all("invalid age" not in ev["detail"] for ev in result["evidence"])


def test_sqlite_probe_picks_the_date_column(tmp_path):
    db = tmp_path / "demo.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE staging_trips (fare REAL, trip_date TEXT)")
    conn.executemany("INSERT INTO staging_trips VALUES (?, ?)", [(1.0, "2026-01-01"), (2.0, "2026-01-05")])
    conn.commit()
    conn.close()
    probe = SqliteProbe({"demo": str(db)})
    assert probe.max_timestamp(urn("staging_trips")) == {"column": "trip_date", "max": "2026-01-05"}
    assert probe.max_timestamp(urn("missing_table")) is None


def test_assess_impact_lists_downstream_consumers():
    a, b, c = urn("source"), urn("direct"), urn("indirect")
    engine, _ = make_engine({"nodes": {a: 0, b: 1, c: 2}, "edges": [(b, a), (c, b)]})
    result = engine.assess_impact(a, "drop column x")
    assert set(result["blast_radius"]) == {b, c}
    assert result["breaking"] == [b]
    assert result["is_safe"] is False


def test_trace_provenance_finds_sources():
    engine, _ = make_engine()
    result = engine.trace_provenance(MART)
    assert result["sources"] == [RAW]
    assert result["transformations"] == [STAGING]


def test_record_finding_writes_an_incident_back():
    engine, dh = make_engine()
    finding = {
        "root_cause_urn": STAGING,
        "verdict": "staging load is 7 days behind",
        "confidence": 0.95,
        "evidence": [{"kind": "freshness", "asset_urn": STAGING, "detail": "latest 2026-01-03", "observed_at": ""}],
        "incident_type": "FRESHNESS",
    }
    assert engine.record_finding(MART, finding) == {"incident_urn": "urn:li:incident:test-1", "status": "ok"}
    (incident,) = dh.incidents
    assert incident["urn"] == MART
    assert incident["incident_type"] == "FRESHNESS"
    assert STAGING in incident["description"]
