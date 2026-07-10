"""Emit SFT training data for the metadata-aware root-cause model.

Reuses the bench's scenario generator and *exact* prompt format, so the model trains
on the same task it's evaluated on. Each example teaches: given lineage + signals +
DataHub context, output the root-cause URN and a one-line reason. The noisy cases —
where the raw signal misleads and only the glossary/SLA disambiguates — are the whole
point: this is how DataHub context gets distilled into a small local model.

Train/eval are kept on different seeds (train=7, bench=42) to reduce leakage.

Usage:
  python training/make_dataset.py --n 4000 --out training/data
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "bench"))
from scenarios import generate  # noqa: E402
from solvers import SYSTEM_PROMPT, build_prompt  # noqa: E402


def reason(sc: dict) -> str:
    root = sc["root_cause_urn"].split(",")[1]
    if sc["issue"] == "freshness":
        if sc["difficulty"] == "noisy":
            return (
                f"{root} refreshes daily but its data lags its upstream — an SLA breach. "
                f"The stage with a larger raw lag is on a weekly SLA, so that lag is normal."
            )
        return f"{root} lags its upstream while its own upstream is fresh — the break is here; downstream stages just carry it."
    if sc["difficulty"] == "noisy":
        return (
            f"The negative length_of_stay at the mart is derived, not a defect there. "
            f"Per the glossary it comes from swapped dates at {root}; fix the source dates."
        )
    return f"The defect propagates unchanged from {root} downstream; {root} is the source-most stage that shows it."


def to_example(sc: dict) -> dict:
    completion = f"{sc['root_cause_urn']}\n\nReason: {reason(sc)}"
    return {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_prompt(sc, with_context=True)},
            {"role": "assistant", "content": completion},
        ]
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=4000)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default=str(Path(__file__).parent / "data"))
    ap.add_argument("--val-frac", type=float, default=0.1)
    args = ap.parse_args()

    scs = generate(n=args.n, seed=args.seed)
    examples = [to_example(s) for s in scs]
    n_val = int(len(examples) * args.val_frac)
    val, train = examples[:n_val], examples[n_val:]

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, split in [("train.jsonl", train), ("val.jsonl", val)]:
        with (out / name).open("w", encoding="utf-8") as f:
            for ex in split:
                f.write(json.dumps(ex) + "\n")
    print(f"Wrote {len(train)} train + {len(val)} val examples to {out}/")


if __name__ == "__main__":
    main()
