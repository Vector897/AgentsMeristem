"""Shared types for AgentsMeristem. Mirrors docs/interfaces.md."""
from __future__ import annotations

from typing import TypedDict


class Evidence(TypedDict):
    """A single observed signal supporting a diagnosis."""

    kind: str  # "freshness" | "schema_diff" | "failed_run" | "volume" | ...
    asset_urn: str
    detail: str
    observed_at: str  # ISO 8601


class Finding(TypedDict):
    """A diagnosis written back to DataHub as an incident + structured properties."""

    root_cause_urn: str
    verdict: str  # human-readable diagnosis
    confidence: float  # 0..1
    evidence: list[Evidence]
    incident_type: str  # FRESHNESS | DATA_SCHEMA | OPERATIONAL | CUSTOM | ...
