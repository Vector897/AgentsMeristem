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

from datetime import datetime
from typing import Any

from .datahub_client import DataHubClient
from .probes import WarehouseProbe
from .types import Finding


def _to_date(ts: str | None) -> datetime | None:
    """Parse the date prefix (YYYY-MM-DD) of a timestamp string."""
    if not ts:
        return None
    try:
        return datetime.strptime(str(ts)[:10], "%Y-%m-%d")
    except ValueError:
        return None


class RootCauseEngine:
    def __init__(
        self,
        gms_url: str = "http://localhost:8080",
        token: str | None = None,
        model: str | None = None,
        probe: WarehouseProbe | None = None,
        quality_probe: Any | None = None,
    ) -> None:
        """model: local endpoint of the fine-tuned 7B (vLLM), or None for a default LLM.
        probe:         reads data timestamps (freshness detection).
        quality_probe: scans tables for data-quality defects (quality detection)."""
        self.dh = DataHubClient(gms_url, token)
        self.model = model
        self.probe = probe
        self.quality_probe = quality_probe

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
        by_hop = sorted(graph["nodes"].items(), key=lambda kv: -kv[1])
        lineage_path = [urn for urn, _ in by_hop]

        # Freshness detection: if a probe is available, read each stage's real max
        # timestamp and find the edge where a downstream stage lags its upstream — that
        # downstream stage is the root cause (it failed to pull the latest data).
        if self.probe is not None:
            result = self._detect_freshness_root_cause(graph, lineage_path)
            if result is not None:
                return result

        # Quality detection: a defect propagates unchanged downstream, so the root
        # cause is the deepest upstream stage that still exhibits it.
        if self.quality_probe is not None:
            result = self._detect_quality_root_cause(graph, lineage_path)
            if result is not None:
                return result

        return {
            "root_cause_urn": "",  # no probe / no gap found -> lineage only
            "lineage_path": lineage_path,
            "candidates": [u for u, h in by_hop if h == (by_hop[0][1] if by_hop else 0)],
            "evidence": [],
            "confidence": 0.0,
            "suggested_action": "",
            "status": "lineage_only",
        }

    def _detect_freshness_root_cause(
        self, graph: dict[str, Any], lineage_path: list[str], min_lag_days: int = 1
    ) -> dict[str, Any] | None:
        """Find the stage whose data lags its upstream — the freshness root cause."""
        ts: dict[str, dict | None] = {u: self.probe.max_timestamp(u) for u in graph["nodes"]}
        worst = None  # (lag_days, downstream_urn, upstream_urn, down_ts, up_ts)
        for down, up in graph["edges"]:
            d, u = _to_date((ts.get(down) or {}).get("max")), _to_date((ts.get(up) or {}).get("max"))
            if d is None or u is None:
                continue
            lag = (u - d).days
            if lag >= min_lag_days and (worst is None or lag > worst[0]):
                worst = (lag, down, up, ts[down], ts[up])
        if worst is None:
            return None

        lag, down, up, down_ts, up_ts = worst
        evidence = [
            {
                "kind": "freshness",
                "asset_urn": down,
                "detail": f"latest data {down_ts['max']} (col {down_ts['column']})",
                "observed_at": down_ts["max"],
            },
            {
                "kind": "freshness",
                "asset_urn": up,
                "detail": f"upstream latest data {up_ts['max']} (col {up_ts['column']})",
                "observed_at": up_ts["max"],
            },
        ]
        down_name = down.split(",")[1] if "," in down else down
        up_name = up.split(",")[1] if "," in up else up
        return {
            "root_cause_urn": down,
            "lineage_path": lineage_path,
            "candidates": [down],
            "evidence": evidence,
            "confidence": min(0.95, 0.6 + 0.05 * lag),
            "suggested_action": (
                f"Re-run the load for {down_name}: its data lags upstream "
                f"{up_name} by {lag} days ({down_ts['max']} vs {up_ts['max']})."
            ),
            "status": "diagnosed",
            "incident_type": "FRESHNESS",
        }

    def assess_impact(
        self, target_urn: str, proposed_change: str, direction: str = "downstream"
    ) -> dict[str, Any]:
        """Preventive: before editing/dropping, who breaks? (forward lineage)."""
        graph = self.dh.get_lineage(target_urn, direction="downstream", max_hops=20)
        blast_radius = [u for u in graph["nodes"] if u != target_urn]
        breaking = [u for u, h in graph["nodes"].items() if h == 1]  # direct consumers
        return {
            "blast_radius": blast_radius,
            "breaking": breaking,
            "is_safe": len(blast_radius) == 0,
            "notes": (
                f"{len(blast_radius)} downstream assets depend on {target_urn.split(',')[1] if ',' in target_urn else target_urn}; "
                f"{len(breaking)} consume it directly. Change '{proposed_change}' will ripple to all of them."
            ),
            "status": "ok",
        }

    def trace_provenance(self, target_urn: str) -> dict[str, Any]:
        """Compliance: prove where an asset/model's data comes from (upstream to sources)."""
        graph = self.dh.get_lineage(target_urn, direction="upstream", max_hops=20)
        edges = graph["edges"]
        children = {e[0] for e in edges}
        parents = {e[1] for e in edges}
        sources = sorted(parents - children)  # upstream-most: are parents, never children
        transformations = sorted((children | parents) - set(sources) - {target_urn})
        return {
            "sources": sources,
            "transformations": transformations,
            "compliance_flags": [],  # extend with PII/residency tags from get_entities
            "status": "ok",
        }

    def _detect_quality_root_cause(
        self, graph: dict[str, Any], lineage_path: list[str]
    ) -> dict[str, Any] | None:
        """Find the deepest upstream stage that still shows a data-quality defect."""
        hops = graph["nodes"]  # urn -> hop distance (0 = symptom target)
        target_urn = next((u for u, h in hops.items() if h == 0), None)
        if target_urn is None:
            return None

        # Selective: only defects that actually reach the symptom's mart count. (A
        # billing symptom won't be blamed on an age defect that forked to demographics.)
        target_labels = {d["label"] for d in self.quality_probe.scan(target_urn)}
        if not target_labels:
            return None

        found: dict[str, list[tuple[int, str, int, int]]] = {}
        for urn in hops:
            for d in self.quality_probe.scan(urn):
                if d["label"] in target_labels:
                    found.setdefault(d["label"], []).append(
                        (hops[urn], urn, d["matched"], d["total"])
                    )

        # among defects present at the target, take the most prevalent there;
        # origin = the deepest upstream stage that still shows it
        def at_target(label: str) -> int:
            return max((m for h, _, m, _ in found[label] if h == 0), default=0)

        label = max(found, key=at_target)
        occurrences = sorted(found[label], key=lambda t: -t[0])  # deepest first
        origin_hop, origin_urn, matched, total = occurrences[0]
        origin_name = origin_urn.split(",")[1] if "," in origin_urn else origin_urn
        pct = (matched / total * 100) if total else 0.0

        evidence = [
            {
                "kind": "data_quality",
                "asset_urn": urn,
                "detail": f"{m} rows fail '{label}' ({m / t * 100:.1f}%)" if t else f"{m} rows",
                "observed_at": "",
            }
            for hop, urn, m, t in sorted(found[label], key=lambda t: t[0])
        ]
        return {
            "root_cause_urn": origin_urn,
            "lineage_path": lineage_path,
            "candidates": [origin_urn],
            "evidence": evidence,
            "confidence": min(0.95, 0.7 + matched / max(total, 1)),
            "suggested_action": (
                f"Fix '{label}' at its origin {origin_name}: {matched} rows "
                f"({pct:.1f}%) violate the rule and propagate downstream."
            ),
            "status": "diagnosed",
            "incident_type": "FIELD",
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
