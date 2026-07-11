"""Run DataHub-Agent-Bench: score each solver's root-cause accuracy and write a leaderboard.

Usage:
  python bench/run.py                          # deterministic baseline only
  BENCH_LLM=1 OPENAI_API_KEY=... python bench/run.py     # + GPT baseline (no-ctx / ctx)
  BENCH_LOCAL_URL=http://localhost:8000/v1 python bench/run.py   # + local fine-tuned 7B

Metrics per solver: overall root-cause accuracy, broken out by issue × difficulty.
The story lives in the noisy buckets: a signal-only rule aces "clean" and fails "noisy";
context-aware models (and the fine-tuned 7B) should recover the noisy cases.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from scenarios import generate  # noqa: E402
from solvers import DeterministicSolver, LLMSolver  # noqa: E402

HERE = Path(__file__).parent
BUCKETS = [("freshness", "clean"), ("freshness", "noisy"), ("quality", "clean"), ("quality", "noisy")]


def score(solver, scenarios) -> dict:
    per = {b: [0, 0] for b in BUCKETS}
    rows = []
    correct = 0
    for sc in scenarios:
        try:
            pred = solver.solve(sc)
        except Exception as e:  # a solver/API failure shouldn't abort the whole run
            pred = f"ERROR: {e}"
        ok = pred == sc["root_cause_urn"]
        correct += ok
        key = (sc["issue"], sc["difficulty"])
        per[key][0] += ok
        per[key][1] += 1
        rows.append({"id": sc["id"], "solver": solver.name, "pred": pred, "gt": sc["root_cause_urn"], "ok": ok})
    return {
        "solver": solver.name,
        "overall": correct / len(scenarios),
        "buckets": {f"{i}/{d}": (per[(i, d)][0] / per[(i, d)][1] if per[(i, d)][1] else 0.0) for i, d in BUCKETS},
        "rows": rows,
    }


def build_solvers() -> list:
    solvers = [DeterministicSolver()]
    if os.environ.get("BENCH_LLM"):
        model = os.environ.get("BENCH_MODEL", "gpt-4o-mini")
        solvers.append(LLMSolver(model, with_context=False))
        solvers.append(LLMSolver(model, with_context=True))
    if os.environ.get("BENCH_LOCAL_URL"):
        solvers.append(
            LLMSolver(
                os.environ.get("BENCH_LOCAL_MODEL", "agentsmeristem-7b"),
                with_context=True,
                base_url=os.environ["BENCH_LOCAL_URL"],
            )
        )
    return solvers


def write_leaderboard(results: list[dict], n: int) -> None:
    # Preserve rows for solvers not run this time (e.g. a fine-tuned model evaluated
    # separately on the cluster), so a local run doesn't drop them.
    current = {r["solver"] for r in results}
    preserved: list[str] = []
    lb_path = HERE / "leaderboard.md"
    if lb_path.exists():
        for ln in lb_path.read_text(encoding="utf-8").splitlines():
            if ln.startswith("| ") and "---" not in ln and not ln.startswith("| Solver"):
                solver = ln.split("|")[1].strip()
                if solver and solver not in current:
                    preserved.append(ln)

    lines = [
        "# DataHub-Agent-Bench — leaderboard",
        "",
        f"Root-cause localization accuracy on {n} synthetic scenarios "
        "(4 buckets: issue × difficulty). Regenerate with `python bench/run.py`.",
        "",
        "| Solver | Overall | freshness/clean | freshness/noisy | quality/clean | quality/noisy |",
        "| ------ | ------- | --------------- | --------------- | ------------- | ------------- |",
    ]
    for r in sorted(results, key=lambda x: -x["overall"]):
        b = r["buckets"]
        lines.append(
            f"| {r['solver']} | {r['overall']:.0%} | {b['freshness/clean']:.0%} | "
            f"{b['freshness/noisy']:.0%} | {b['quality/clean']:.0%} | {b['quality/noisy']:.0%} |"
        )
    lines.extend(preserved)
    lines += [
        "",
        "**Reading it, honestly:** the signal-only rule structurally can't do noisy quality (0%).",
        "A strong zero-shot API model lands ~81-82% either way — DataHub context lifts the hard",
        "freshness cases but *distracts it on the easy ones* (clean drops), so context is not a free",
        "lunch for a general model. The fine-tuned local 7B scores 100% — but that is the",
        "in-distribution fine-tuning advantage (trained on this distribution), not a small model",
        "out-reasoning a big one. See the caveat.",
        "",
        "**Caveat (read before quoting the 7B number):** train (seed 7) and eval (seed 42) draw from",
        "the *same* generator, and its glossary is explicit — so the 100% reflects in-distribution",
        "pattern mastery, not real-world robustness. What's solid: the signal-only floor on noisy",
        "quality (0%), that context is necessary-but-not-sufficient for a zero-shot model, and that",
        "fine-tuning distills the task into a small local zero-egress model. To harden: hold out",
        "unseen patterns (leaderboard_holdout.md), rule-only glossary, more real cases.",
        "",
    ]
    (HERE / "leaderboard.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    n = int(os.environ.get("BENCH_N", "200"))
    scenarios = generate(n=n, seed=42)
    results = [score(s, scenarios) for s in build_solvers()]

    for r in results:
        print(f"\n{r['solver']}: overall {r['overall']:.1%}")
        for k, v in r["buckets"].items():
            print(f"    {k:18s} {v:.1%}")

    write_leaderboard(results, n)
    with (HERE / "results.jsonl").open("w", encoding="utf-8") as f:
        for r in results:
            for row in r["rows"]:
                f.write(json.dumps(row) + "\n")
    print(f"\nWrote {HERE / 'leaderboard.md'} and results.jsonl")


if __name__ == "__main__":
    main()
