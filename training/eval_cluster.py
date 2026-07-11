"""Evaluate the fine-tuned model on DataHub-Agent-Bench (direct transformers generation).

No server needed — loads base + LoRA adapter and generates for each scenario, reusing the
bench's exact scenarios and prompt format. Scores per bucket and appends the row to
bench/leaderboard.md next to the deterministic baseline.

Usage:
  python training/eval_cluster.py --adapter training/out/agentsmeristem-7b
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "bench"))
from scenarios import generate, generate_holdout  # noqa: E402
from solvers import SYSTEM_PROMPT, build_prompt  # noqa: E402

BUCKETS_MAIN = [("freshness", "clean"), ("freshness", "noisy"), ("quality", "clean"), ("quality", "noisy")]
BUCKETS_HOLDOUT = [("freshness", "holdout"), ("quality", "holdout")]
_URN_RE = re.compile(r"urn:li:dataset:\([^)]*\)")


def extract_urn(text: str) -> str:
    m = _URN_RE.search(text)
    return m.group(0) if m else text.strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="Qwen/Qwen2.5-Coder-7B-Instruct")
    ap.add_argument("--adapter", default=str(ROOT / "training" / "out" / "agentsmeristem-7b"))
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--label", default="agentsmeristem-7b (ctx)")
    ap.add_argument("--holdout", action="store_true", help="evaluate on unseen pattern families")
    args = ap.parse_args()

    if args.holdout:
        scenarios = generate_holdout(n=args.n, seed=99)
        BUCKETS = BUCKETS_HOLDOUT
        if args.label == "agentsmeristem-7b (ctx)":
            args.label = "agentsmeristem-7b (holdout)"
    else:
        scenarios = generate(n=args.n, seed=42)
        BUCKETS = BUCKETS_MAIN

    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(args.base)
    model = AutoModelForCausalLM.from_pretrained(args.base, dtype=torch.bfloat16, device_map="auto")
    model = PeftModel.from_pretrained(model, args.adapter)
    model.eval()

    per = {b: [0, 0] for b in BUCKETS}
    correct = 0
    for i, sc in enumerate(scenarios):
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_prompt(sc, with_context=True)},
        ]
        inputs = tok.apply_chat_template(
            messages, add_generation_prompt=True, return_tensors="pt", return_dict=True
        ).to(model.device)
        with torch.no_grad():
            out = model.generate(**inputs, max_new_tokens=128, do_sample=False, pad_token_id=tok.eos_token_id)
        reply = tok.decode(out[0][inputs["input_ids"].shape[1] :], skip_special_tokens=True)
        pred = extract_urn(reply)
        ok = pred == sc["root_cause_urn"]
        correct += ok
        key = (sc["issue"], sc["difficulty"])
        per[key][0] += ok
        per[key][1] += 1
        if i % 25 == 0:
            print(f"  {i}/{len(scenarios)} ...", flush=True)

    overall = correct / len(scenarios)
    buckets = {f"{i}/{d}": (per[(i, d)][0] / per[(i, d)][1] if per[(i, d)][1] else 0.0) for i, d in BUCKETS}
    print(f"\n{args.label}: overall {overall:.1%}")
    for k, v in buckets.items():
        print(f"    {k:18s} {v:.1%}")

    if args.holdout:
        lb = ROOT / "bench" / "leaderboard_holdout.md"
        header = (
            "# DataHub-Agent-Bench — held-out generalization\n\n"
            "Unseen pattern families (stale external source; mid-pipeline defect) the model "
            "was NOT trained on. A drop from the in-distribution 100% here is the honest, "
            "generalization number.\n\n"
            "| Solver | Overall | freshness/holdout | quality/holdout |\n"
            "| ------ | ------- | ----------------- | --------------- |\n"
        )
        row = f"| {args.label} | {overall:.0%} | {buckets['freshness/holdout']:.0%} | {buckets['quality/holdout']:.0%} |\n"
        if lb.exists():
            text = lb.read_text(encoding="utf-8")
            text = text if args.label in text else text + row
        else:
            text = header + row
        lb.write_text(text, encoding="utf-8")
    else:
        lb = ROOT / "bench" / "leaderboard.md"
        row = (
            f"| {args.label} | {overall:.0%} | {buckets['freshness/clean']:.0%} | "
            f"{buckets['freshness/noisy']:.0%} | {buckets['quality/clean']:.0%} | {buckets['quality/noisy']:.0%} |\n"
        )
        text = lb.read_text(encoding="utf-8") if lb.exists() else ""
        if row not in text:
            lines = text.splitlines(keepends=True)
            idx = max((i for i, ln in enumerate(lines) if ln.startswith("| ")), default=len(lines) - 1)
            lines.insert(idx + 1, row)
            lb.write_text("".join(lines), encoding="utf-8")
    print(f"\nWrote {lb}")


if __name__ == "__main__":
    main()
