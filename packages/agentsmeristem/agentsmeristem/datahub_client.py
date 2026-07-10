"""Thin client over DataHub OSS: read context, write findings.

Lineage reads use the GMS `/relationships` REST endpoint (fast, 1-hop, no slice
search) rather than the GraphQL `searchAcrossLineage` (which slice-times-out on a
constrained box). Lineage is modeled as `DownstreamOf` edges:
    OUTGOING DownstreamOf  = the asset's upstreams (it is downstream of its sources)
    INCOMING DownstreamOf  = the asset's downstreams
The incident write-back uses GraphQL `raiseIncident` (the MCP server has no incident
tool — that gap is part of why this project exists; see DECISIONS.md).

Status: get_lineage is wired (W1, verified against showcase-ecommerce). search /
get_entities / write tools still stubbed.
"""
from __future__ import annotations

from typing import Any

import httpx


class DataHubClient:
    def __init__(self, gms_url: str, token: str | None = None) -> None:
        self.gms_url = gms_url.rstrip("/")
        self.token = token
        self._headers = {"Authorization": f"Bearer {token}"} if token else {}

    # ── reads ────────────────────────────────────────────────
    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        """Structured keyword search over the catalog. TODO(W1)."""
        raise NotImplementedError("DataHubClient.search — wire in W1")

    def _relationships(self, urn: str, direction_api: str, count: int = 200) -> list[str]:
        """Fetch 1-hop DownstreamOf neighbours. direction_api: OUTGOING | INCOMING."""
        resp = httpx.get(
            f"{self.gms_url}/relationships",
            params={
                "urn": urn,
                "types": "DownstreamOf",
                "direction": direction_api,
                "count": count,
            },
            headers=self._headers,
            timeout=30.0,
        )
        resp.raise_for_status()
        return [rel["entity"] for rel in resp.json().get("relationships", [])]

    def get_lineage(
        self,
        urn: str,
        direction: str = "upstream",
        max_hops: int = 10,
        datasets_only: bool = True,
    ) -> dict[str, Any]:
        """Fetch the lineage subgraph around an entity by BFS over DownstreamOf edges.

        Returns:
            root:      the starting urn
            direction: "upstream" | "downstream"
            nodes:     {urn: hop_distance}
            edges:     [[from_urn, to_urn], ...]
        datasets_only filters out column-level (schemaField) nodes to keep the
        table-level graph readable; set False to include column lineage.
        """
        direction_api = "OUTGOING" if direction == "upstream" else "INCOMING"
        nodes: dict[str, int] = {urn: 0}
        edges: list[list[str]] = []
        frontier = [urn]
        for hop in range(1, max_hops + 1):
            nxt: list[str] = []
            for node in frontier:
                for neighbor in self._relationships(node, direction_api):
                    if datasets_only and not neighbor.startswith("urn:li:dataset:"):
                        continue
                    edges.append([node, neighbor])
                    if neighbor not in nodes:
                        nodes[neighbor] = hop
                        nxt.append(neighbor)
            if not nxt:
                break
            frontier = nxt
        return {"root": urn, "direction": direction, "nodes": nodes, "edges": edges}

    def get_entities(self, urns: list[str]) -> list[dict[str, Any]]:
        """Batch-fetch entity aspects (schema, freshness, ownership). TODO(W1)."""
        raise NotImplementedError("DataHubClient.get_entities — wire in W1")

    def _graphql(self, query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
        resp = httpx.post(
            f"{self.gms_url}/api/graphql",
            json={"query": query, "variables": variables or {}},
            headers=self._headers,
            timeout=30.0,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("errors"):
            raise RuntimeError(f"GraphQL error: {data['errors'][0].get('message')}")
        return data["data"]

    # ── writes (the loop) ────────────────────────────────────
    def raise_incident(
        self, urn: str, title: str, description: str, incident_type: str = "CUSTOM"
    ) -> str:
        """Open a DataHub incident via GraphQL; returns the incident URN.

        incident_type: FRESHNESS | VOLUME | FIELD | SQL | DATA_SCHEMA | OPERATIONAL | CUSTOM
        Verified against GMS v1.5.0.6.
        """
        q = """
        mutation raise($input: RaiseIncidentInput!) { raiseIncident(input: $input) }
        """
        data = self._graphql(
            q,
            {
                "input": {
                    "resourceUrn": urn,
                    "type": incident_type,
                    "title": title,
                    "description": description,
                }
            },
        )
        return data["raiseIncident"]

    def set_structured_properties(self, urn: str, props: dict[str, Any]) -> None:
        """Persist typed findings (root_cause, agent_verdict, confidence, ...).

        Requires the structured-property definitions to exist first (created once via
        the SDK). Deferred to W1+ — record_finding uses raise_incident for now.
        """
        raise NotImplementedError("set_structured_properties — needs property defs (W1+)")
