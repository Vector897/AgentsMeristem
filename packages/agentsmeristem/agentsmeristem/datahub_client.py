"""Thin client over DataHub OSS: read context, write findings.

Reads use the acryl-datahub SDK / GraphQL; the incident write-back uses GraphQL
`raiseIncident` (the MCP server has no incident tool — that gap is part of why
this project exists; see docs/interfaces.md and DECISIONS.md).

Status: scaffold. Methods define the surface the engine depends on; real calls
are wired in W1 once the DataHub quickstart is up.
"""
from __future__ import annotations

from typing import Any


class DataHubClient:
    def __init__(self, gms_url: str, token: str | None = None) -> None:
        self.gms_url = gms_url.rstrip("/")
        self.token = token

    # ── reads ────────────────────────────────────────────────
    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        """Structured keyword search over the catalog. TODO(W1)."""
        raise NotImplementedError("DataHubClient.search — wire in W1")

    def get_lineage(
        self, urn: str, direction: str = "upstream", max_hops: int = 10
    ) -> dict[str, Any]:
        """Fetch the lineage subgraph around an entity.

        This is the backbone of root-cause traversal. Open question (ROADMAP W0):
        does OSS return column-level paths directly, or must we assemble them?
        TODO(W1).
        """
        raise NotImplementedError("DataHubClient.get_lineage — wire in W1")

    def get_entities(self, urns: list[str]) -> list[dict[str, Any]]:
        """Batch-fetch entity aspects (schema, freshness, ownership). TODO(W1)."""
        raise NotImplementedError("DataHubClient.get_entities — wire in W1")

    # ── writes (the loop) ────────────────────────────────────
    def raise_incident(
        self, urn: str, title: str, description: str, incident_type: str
    ) -> str:
        """Open a DataHub incident via GraphQL; returns the incident URN. TODO(W1)."""
        raise NotImplementedError("DataHubClient.raise_incident — wire in W1")

    def set_structured_properties(self, urn: str, props: dict[str, Any]) -> None:
        """Persist typed findings (root_cause, agent_verdict, confidence, ...). TODO(W1)."""
        raise NotImplementedError("DataHubClient.set_structured_properties — wire in W1")
