"""RootCauseEngine — the shared lineage-reasoning core.

detect -> traverse lineage (deterministic BFS) -> diagnose (fine-tuned 7B)
       -> write back (incident + structured properties)

The traversal is deterministic graph work (explainable, reproducible); the LLM
only discriminates the true root cause among candidates. This external-signal
grounding is why the model can be small and local — see arXiv:2310.01798.

Status: scaffold. Each method returns a well-formed result with status="stub" so
the full path (agent -> MCP -> engine -> response) is exercisable now; real logic
lands in W1. Shapes match docs/interfaces.md exactly.
"""
from __future__ import annotations

from typing import Any

from .datahub_client import DataHubClient
from .types import Finding


class RootCauseEngine:
    def __init__(
        self,
        gms_url: str = "http://localhost:8080",
        token: str | None = None,
        model: str | None = None,
    ) -> None:
        """model: local endpoint of the fine-tuned 7B (vLLM), or None to use a default LLM."""
        self.dh = DataHubClient(gms_url, token)
        self.model = model

    # ── read: the three vignettes ────────────────────────────
    def trace_root_cause(
        self, target_urn: str, symptom: str, max_hops: int = 10
    ) -> dict[str, Any]:
        """On-call: walk upstream lineage from a symptom to the root cause.

        Planned flow (W1):
          1. self.dh.get_lineage(target_urn, "upstream", max_hops)
          2. deterministic BFS -> candidate paths
          3. self.dh.get_entities(candidates) -> freshness/schema/run signals
          4. LLM discriminates the true root among candidates -> evidence chain
        """
        return {
            "root_cause_urn": "",
            "lineage_path": [],
            "evidence": [],
            "confidence": 0.0,
            "suggested_action": "",
            "status": "stub",  # TODO(W1): implement
        }

    def assess_impact(
        self, target_urn: str, proposed_change: str, direction: str = "downstream"
    ) -> dict[str, Any]:
        """Preventive: before editing/dropping, who breaks? (forward lineage)."""
        return {
            "blast_radius": [],
            "breaking": [],
            "is_safe": True,
            "notes": "",
            "status": "stub",  # TODO(W1)
        }

    def trace_provenance(self, target_urn: str) -> dict[str, Any]:
        """Compliance: prove where an asset/model's data comes from."""
        return {
            "sources": [],
            "transformations": [],
            "compliance_flags": [],
            "status": "stub",  # TODO(W1)
        }

    # ── write: the loop ──────────────────────────────────────
    def record_finding(self, target_urn: str, finding: Finding) -> dict[str, Any]:
        """Write back: raise an incident + set structured properties.

        Planned flow (W1):
          incident_urn = self.dh.raise_incident(target_urn, ...)
          self.dh.set_structured_properties(target_urn, {root_cause, agent_verdict, ...})
        """
        return {"incident_urn": "", "status": "stub"}  # TODO(W1)
