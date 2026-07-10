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

        Flow:
          1. get_lineage(upstream) -> real subgraph  [DONE]
          2. rank upstream candidates by signals (freshness/schema/run)  [W1: needs get_entities]
          3. LLM discriminates the true root among candidates  [W1]
        Currently returns the real upstream lineage_path; diagnosis (root_cause +
        confidence) is pending the signal + LLM stages -> status "lineage_only".
        """
        graph = self.dh.get_lineage(target_urn, direction="upstream", max_hops=max_hops)
        # deepest-upstream ordering: the candidates furthest from the symptom
        by_hop = sorted(graph["nodes"].items(), key=lambda kv: -kv[1])
        lineage_path = [urn for urn, _ in by_hop]
        return {
            "root_cause_urn": "",  # pending signal-ranking + LLM (W1)
            "lineage_path": lineage_path,
            "candidates": [u for u, h in by_hop if h == (by_hop[0][1] if by_hop else 0)],
            "evidence": [],
            "confidence": 0.0,
            "suggested_action": "",
            "status": "lineage_only",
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
        """Write back: raise a DataHub incident carrying the diagnosis, so the next
        person or agent inherits it. (Structured-property write-back is W1+.)"""
        root = finding.get("root_cause_urn", "")
        title = f"[AgentsMeristem] {finding.get('verdict', 'finding')}"
        desc_lines = [
            finding.get("verdict", ""),
            f"Root cause: {root}" if root else "",
            f"Confidence: {finding.get('confidence', 0.0):.2f}",
        ]
        for ev in finding.get("evidence", []):
            desc_lines.append(f"- {ev.get('kind')}: {ev.get('detail')} ({ev.get('asset_urn')})")
        description = "\n".join(line for line in desc_lines if line)
        incident_urn = self.dh.raise_incident(
            urn=target_urn,
            title=title,
            description=description,
            incident_type=finding.get("incident_type", "CUSTOM"),
        )
        return {"incident_urn": incident_urn, "status": "ok"}
