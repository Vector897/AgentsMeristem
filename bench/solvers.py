"""Solvers for DataHub-Agent-Bench. Each maps a scenario -> a predicted root-cause URN.

- DeterministicSolver: AgentsMeristem's signal-only boundary rule (no context). Solves
  the clean cases; the noisy cases are designed to fool a signal-only rule.
- LLMSolver: prompts an OpenAI-compatible chat model. `with_context` toggles the DataHub
  context (glossary/SLA) for the ablation. Point `base_url` at a vLLM server to evaluate
  a local fine-tuned model (the same class, different endpoint).
"""
from __future__ import annotations

import json
import os
from datetime import date

# ── Deterministic (signal-only) baseline ────────────────────────────────


def _d(iso: str) -> date:
    return date.fromisoformat(iso[:10])


class DeterministicSolver:
    name = "deterministic (signal-only)"

    def solve(self, sc: dict) -> str:
        if sc["issue"] == "freshness":
            return self._freshness(sc)
        return self._quality(sc)

    def _freshness(self, sc: dict) -> str:
        by_urn = {s["urn"]: s for s in sc["stages"]}
        worst_lag, worst_root = -1, ""
        for s in sc["stages"]:
            for up in s["upstream"]:
                lag = (_d(by_urn[up]["signal"]["max_ts"]) - _d(s["signal"]["max_ts"])).days
                if lag > worst_lag:
                    worst_lag, worst_root = lag, s["urn"]
        return worst_root

    def _quality(self, sc: dict) -> str:
        leaf = next(s for s in sc["stages"] if s["urn"] == sc["symptom_urn"])
        leaf_labels = {d["label"] for d in leaf["signal"]["defects"]}
        # a defect propagates downstream unchanged, so its origin is the source-most
        # (smallest hop; hop 0 = source here) stage that still shows the symptom's defect
        best_hop, best_urn = 10**9, sc["symptom_urn"]
        for s in sc["stages"]:
            if any(d["label"] in leaf_labels for d in s["signal"]["defects"]):
                if s["hop"] < best_hop:
                    best_hop, best_urn = s["hop"], s["urn"]
        return best_urn


# ── LLM solver (API or local vLLM) ──────────────────────────────────────

_SYSTEM = (
    "You are a data reliability engineer. Given a pipeline's lineage, per-stage signals, "
    "and (optionally) DataHub context, identify the single upstream stage that is the ROOT "
    "CAUSE of the reported symptom. Reply with ONLY the stage's URN, nothing else."
)


def _prompt(sc: dict, with_context: bool) -> str:
    lines = [f"Symptom on: {sc['symptom_urn']}"]
    if sc.get("symptom_defect"):
        lines.append(f"Reported problem: {sc['symptom_defect']}")
    lines.append(f"Issue type: {sc['issue']}")
    lines.append("\nLineage stages (source first):")
    for s in sorted(sc["stages"], key=lambda x: x["hop"]):
        sig = s["signal"]
        if "max_ts" in sig:
            extra = f"latest data {sig['max_ts']}" + (f", SLA={s.get('sla')}" if with_context else "")
        else:
            defs = "; ".join(f"{d['matched']} rows {d['label']}" for d in sig["defects"]) or "clean"
            extra = defs
        up = ", ".join(u.split(",")[1] for u in s["upstream"]) or "(source)"
        lines.append(f"  hop {s['hop']}: {s['urn']}  | upstream: {up} | {extra}")
    if with_context and sc.get("glossary"):
        lines.append("\nDataHub glossary/context:")
        for g in sc["glossary"]:
            lines.append(f"  - {g['term']}: {g['definition']}")
    lines.append("\nRoot-cause stage URN:")
    return "\n".join(lines)


class LLMSolver:
    def __init__(
        self,
        model: str = "gpt-4o-mini",
        with_context: bool = True,
        base_url: str | None = None,
        api_key: str | None = None,
    ) -> None:
        self.model = model
        self.with_context = with_context
        self.base_url = base_url or os.environ.get("OPENAI_BASE_URL")
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "sk-none")
        self.name = f"{model} ({'ctx' if with_context else 'no-ctx'})"

    def solve(self, sc: dict) -> str:
        # Imported lazily so the deterministic solver runs with no extra deps.
        from openai import OpenAI

        client = OpenAI(base_url=self.base_url, api_key=self.api_key)
        resp = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": _SYSTEM},
                {"role": "user", "content": _prompt(sc, self.with_context)},
            ],
            temperature=0,
            max_tokens=200,
        )
        text = (resp.choices[0].message.content or "").strip()
        # extract the first urn:li:dataset:(...) from the reply
        start = text.find("urn:li:dataset:")
        if start == -1:
            return text
        depth, i = 0, start
        while i < len(text):
            if text[i] == "(":
                depth += 1
            elif text[i] == ")":
                depth -= 1
                if depth == 0:
                    return text[start : i + 1]
            i += 1
        return text[start:]


# Export the prompt builder so training data uses the exact same format.
build_prompt = _prompt
SYSTEM_PROMPT = _SYSTEM
