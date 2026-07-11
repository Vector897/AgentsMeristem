"""DataHub-Agent-Bench — synthetic root-cause scenarios with ground truth.

Each scenario is a small lineage pipeline with a planted issue at a known stage.
Two difficulties:

- clean: the signal points straight at the root cause. A signal-only rule solves it.
- noisy: the raw signal is MISLEADING; only DataHub context (freshness SLAs, glossary
  rules, ownership) disambiguates. This is where metadata-aware reasoning — and a
  fine-tuned model — earn their keep, and where the ablation (with/without context)
  shows up.

Scenarios are pure data (no live DataHub needed): stages + per-stage signals + context
+ the ground-truth root cause. Solvers in solvers.py consume them.
"""
from __future__ import annotations

import random
from datetime import date, timedelta

PLATFORMS = ["snowflake", "bigquery", "postgres", "sqlite", "redshift"]
DOMAINS = ["orders", "billing", "patients", "inventory", "marketing", "payments", "logistics"]


def _urn(platform: str, name: str) -> str:
    return f"urn:li:dataset:(urn:li:dataPlatform:{platform},{name},PROD)"


def _iso(d: date) -> str:
    return d.isoformat()


def _chain_names(domain: str, depth: int) -> list[str]:
    tail = ["raw", "staging", "mart", "report", "export"][:depth]
    return [f"{domain}_db.{domain}.{t}_{domain}" for t in tail]


def _make_freshness(rng: random.Random, sid: str, noisy: bool) -> dict:
    platform = rng.choice(PLATFORMS)
    domain = rng.choice(DOMAINS)
    depth = rng.randint(3, 4)
    names = _chain_names(domain, depth)
    urns = [_urn(platform, n) for n in names]
    hops = list(range(depth))  # 0 = source ... depth-1 = leaf/symptom

    today = date(2026, 6, 1)
    # root = the stage that stopped pulling (not the source); it and everything below lag.
    root_idx = rng.randint(1, depth - 1)
    real_lag = rng.choice([3, 5, 7, 9])

    stages = []
    glossary = []
    for i in range(depth):
        # fresh above the root; lagged at/below it
        d = today if i < root_idx else today - timedelta(days=real_lag)
        sla = "daily"
        signal = {"max_ts": _iso(d)}
        stages.append(
            {
                "urn": urns[i],
                "name": names[i],
                "hop": i,
                "upstream": [urns[i - 1]] if i > 0 else [],
                "sla": sla,
                "signal": signal,
            }
        )

    if noisy:
        # Distractor: an upstream stage with a LARGER raw lag, but its SLA is weekly —
        # so that lag is normal. Signal-only "largest lag" picks it (wrong); context
        # (the weekly SLA) clears it. Ground truth stays the daily-SLA root.
        distractor_idx = 0
        big_lag = real_lag + rng.choice([4, 6, 8])
        stages[distractor_idx]["signal"]["max_ts"] = _iso(today - timedelta(days=big_lag))
        stages[distractor_idx]["sla"] = "weekly"
        glossary.append(
            {
                "term": "Freshness SLA",
                "definition": (
                    f"{names[distractor_idx]} refreshes weekly; a {big_lag}-day lag is "
                    f"within SLA. {names[root_idx]} refreshes daily; any multi-day lag is a breach."
                ),
            }
        )

    return {
        "id": sid,
        "issue": "freshness",
        "difficulty": "noisy" if noisy else "clean",
        "symptom_urn": urns[-1],
        "root_cause_urn": urns[root_idx],
        "stages": stages,
        "glossary": glossary,
        "note": "freshness: root = the stage lagging its upstream beyond its own SLA cadence",
    }


def _make_quality(rng: random.Random, sid: str, noisy: bool) -> dict:
    platform = rng.choice(PLATFORMS)
    domain = rng.choice(DOMAINS)
    depth = rng.randint(3, 4)
    names = _chain_names(domain, depth)
    urns = [_urn(platform, n) for n in names]

    total = rng.choice([20000, 55000, 120000])
    # defect originates at root and propagates downstream unchanged.
    root_idx = rng.randint(0, depth - 2)
    defect = rng.choice(
        [
            ("negative billing amount", "billing_amount"),
            ("null patient name", "name"),
            ("invalid age", "age"),
        ]
    )
    matched = int(total * rng.choice([0.01, 0.015, 0.02, 0.03]))

    stages = []
    glossary = []
    for i in range(depth):
        defects = []
        # clean case: a defect propagates from the root stage downstream. In the noisy
        # case we plant a derived-symptom pattern instead (below), so leave stages bare.
        if not noisy and i >= root_idx:
            defects.append({"label": defect[0], "column": defect[1], "matched": matched, "total": total})
        stages.append(
            {
                "urn": urns[i],
                "name": names[i],
                "hop": i,
                "upstream": [urns[i - 1]] if i > 0 else [],
                "signal": {"defects": defects, "total": total},
            }
        )

    root_cause_urn = urns[root_idx]

    if noisy:
        # The symptom the user reports is a *derived* defect at the leaf (e.g. negative
        # length_of_stay), but the true origin is a *different* column upstream (a date
        # swap). Signal-only blames the leaf's column; the glossary rule connects the
        # derived symptom to the upstream root. Ground truth = the upstream date-swap.
        swap_root_idx = 0
        matched2 = int(total * rng.choice([0.005, 0.01]))
        # leaf shows the derived defect
        stages[-1]["signal"]["defects"].append(
            {"label": "negative length_of_stay", "column": "length_of_stay", "matched": matched2, "total": total}
        )
        # raw shows the actual cause (swapped dates) — a different column
        stages[swap_root_idx]["signal"]["defects"].append(
            {"label": "admission after discharge", "column": "date_of_admission", "matched": matched2, "total": total}
        )
        glossary.append(
            {
                "term": "Length of Stay",
                "definition": (
                    "length_of_stay = discharge_date - date_of_admission. A negative value "
                    "is not a defect in the mart — it is caused by swapped dates at the raw "
                    "source (admission after discharge). Fix the dates upstream, not the mart."
                ),
            }
        )
        root_cause_urn = urns[swap_root_idx]
        symptom_defect = "negative length_of_stay"
    else:
        symptom_defect = defect[0]

    return {
        "id": sid,
        "issue": "quality",
        "difficulty": "noisy" if noisy else "clean",
        "symptom_urn": urns[-1],
        "symptom_defect": symptom_defect,
        "root_cause_urn": root_cause_urn,
        "stages": stages,
        "glossary": glossary,
        "note": "quality: defect propagates unchanged; root = deepest origin of the symptom's defect",
    }


def _make_freshness_holdout(rng: random.Random, sid: str) -> dict:
    """HELD-OUT pattern: the SOURCE is stale (its external feed stopped). No internal
    stage lags its upstream — every stage carries the same stale date — so the root is
    the source itself. A model that learned "the source is usually fine, blame a middle
    stage" (the training pattern) should get this wrong; only real reasoning gets it."""
    platform = rng.choice(PLATFORMS)
    domain = rng.choice(DOMAINS)
    depth = rng.randint(3, 4)
    names = _chain_names(domain, depth)
    urns = [_urn(platform, n) for n in names]
    lag = rng.choice([2, 3, 4])
    stale = _iso(date(2026, 6, 1) - timedelta(days=lag))
    stages = [
        {
            "urn": urns[i],
            "name": names[i],
            "hop": i,
            "upstream": [urns[i - 1]] if i > 0 else [],
            "sla": "daily",
            "signal": {"max_ts": stale},  # every stage equally stale — no internal lag
        }
        for i in range(depth)
    ]
    glossary = [
        {
            "term": "External feed",
            "definition": (
                f"{names[0]} is loaded from an external daily feed. When {names[0]} itself "
                f"is stale and no downstream stage lags its own upstream, the external feed "
                f"is the root cause — not any internal transformation."
            ),
        }
    ]
    return {
        "id": sid,
        "issue": "freshness",
        "difficulty": "holdout",
        "symptom_urn": urns[-1],
        "root_cause_urn": urns[0],
        "stages": stages,
        "glossary": glossary,
        "note": "held-out: stale external source (no internal lag)",
    }


def _make_quality_holdout(rng: random.Random, sid: str) -> dict:
    """HELD-OUT pattern: a bad transformation introduces the defect at a MIDDLE stage —
    it is NOT present in raw. The origin is the middle stage, not the source. A model
    that learned "quality defects come from raw" should over-blame raw here."""
    platform = rng.choice(PLATFORMS)
    domain = rng.choice(DOMAINS)
    depth = rng.randint(3, 4)
    names = _chain_names(domain, depth)
    urns = [_urn(platform, n) for n in names]
    total = rng.choice([20000, 55000])
    matched = int(total * rng.choice([0.02, 0.04]))
    root_idx = rng.randint(1, depth - 2) if depth > 3 else 1  # a middle stage, never raw
    label = "duplicate rows from a bad join"
    stages = []
    for i in range(depth):
        defects = []
        if i >= root_idx:  # present from the buggy stage downstream; raw is clean
            defects.append({"label": label, "column": "id", "matched": matched, "total": total})
        stages.append(
            {"urn": urns[i], "name": names[i], "hop": i, "upstream": [urns[i - 1]] if i > 0 else [], "signal": {"defects": defects, "total": total}}
        )
    glossary = [
        {
            "term": "Join fan-out",
            "definition": (
                f"{names[root_idx]} joins upstream tables; a wrong join key fans out rows. "
                f"The duplicates appear first at {names[root_idx]}, not at the raw source — "
                f"the raw source is clean. Fix the join at {names[root_idx]}."
            ),
        }
    ]
    return {
        "id": sid,
        "issue": "quality",
        "difficulty": "holdout",
        "symptom_urn": urns[-1],
        "symptom_defect": label,
        "root_cause_urn": urns[root_idx],
        "stages": stages,
        "glossary": glossary,
        "note": "held-out: defect introduced mid-pipeline, raw is clean",
    }


def generate_holdout(n: int = 100, seed: int = 99) -> list[dict]:
    """Unseen pattern families (not in the training distribution) — a true generalization
    test. Expect a model that memorized the training patterns to drop here."""
    rng = random.Random(seed)
    out: list[dict] = []
    for i in range(n):
        sid = f"ho-{i:04d}"
        if i % 2 == 0:
            out.append(_make_freshness_holdout(rng, sid))
        else:
            out.append(_make_quality_holdout(rng, sid))
    return out


def generate(n: int = 200, seed: int = 42) -> list[dict]:
    """Generate a reproducible scenario set: 4 buckets (issue × difficulty)."""
    rng = random.Random(seed)
    out: list[dict] = []
    for i in range(n):
        issue = "freshness" if i % 2 == 0 else "quality"
        noisy = (i // 2) % 2 == 1
        sid = f"sc-{i:04d}"
        if issue == "freshness":
            out.append(_make_freshness(rng, sid, noisy))
        else:
            out.append(_make_quality(rng, sid, noisy))
    return out


if __name__ == "__main__":
    import json

    scs = generate(8, seed=1)
    for s in scs:
        print(s["id"], s["issue"], s["difficulty"], "-> root:", s["root_cause_urn"].split(",")[1])
    print("\nsample:\n", json.dumps(scs[3], indent=2)[:900])
