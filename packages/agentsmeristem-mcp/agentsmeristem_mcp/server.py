"""MCP server exposing AgentsMeristem's four tools to any MCP host.

Read tools are annotated read-only; record_finding mutates DataHub. Connection
config comes from the environment:
    DATAHUB_GMS_URL     (default http://localhost:8080)
    DATAHUB_GMS_TOKEN   (optional PAT)
    MERISTEM_MODEL      (optional local vLLM endpoint for the fine-tuned 7B)
    MERISTEM_SQLITE_DBS (optional freshness probe: "instance=path;instance2=path2")
"""
from __future__ import annotations

import os

from mcp.server.fastmcp import FastMCP

from agentsmeristem import RootCauseEngine
from agentsmeristem.probes import SqliteProbe, SqliteQualityProbe
from agentsmeristem.types import Finding


def _db_paths() -> dict[str, str]:
    """Parse MERISTEM_SQLITE_DBS="instance=path;instance2=path2" into a mapping."""
    spec = os.environ.get("MERISTEM_SQLITE_DBS", "").strip()
    paths: dict[str, str] = {}
    for pair in spec.split(";"):
        if "=" in pair:
            inst, path = pair.split("=", 1)
            paths[inst.strip()] = path.strip()
    return paths


mcp = FastMCP("agentsmeristem")

_paths = _db_paths()
_engine = RootCauseEngine(
    gms_url=os.environ.get("DATAHUB_GMS_URL", "http://localhost:8080"),
    token=os.environ.get("DATAHUB_GMS_TOKEN"),
    model=os.environ.get("MERISTEM_MODEL"),
    probe=SqliteProbe(_paths) if _paths else None,
    quality_probe=SqliteQualityProbe(_paths) if _paths else None,
)


@mcp.tool()
def trace_root_cause(target_urn: str, symptom: str, max_hops: int = 10) -> dict:
    """Walk upstream lineage from a downstream symptom to the root cause.

    Use when a dataset, dashboard, or report shows a problem (stale, empty, wrong)
    and you need the upstream asset that caused it.
    """
    return _engine.trace_root_cause(target_urn, symptom, max_hops)


@mcp.tool()
def assess_impact(target_urn: str, proposed_change: str, direction: str = "downstream") -> dict:
    """Before editing or dropping an asset, find what breaks downstream."""
    return _engine.assess_impact(target_urn, proposed_change, direction)


@mcp.tool()
def trace_provenance(target_urn: str) -> dict:
    """Trace an asset/model back to its ultimate sources for compliance/provenance."""
    return _engine.trace_provenance(target_urn)


@mcp.tool()
def record_finding(target_urn: str, finding: Finding) -> dict:
    """Write a diagnosis back to DataHub: raise an incident + set structured properties,
    so the next person or agent inherits the conclusion. (This tool mutates DataHub.)"""
    return _engine.record_finding(target_urn, finding)


def main() -> None:
    """Console entrypoint: run over stdio (works with Claude Desktop, Cursor, etc.)."""
    mcp.run()


if __name__ == "__main__":
    main()
