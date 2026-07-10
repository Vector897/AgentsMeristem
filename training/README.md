# training — metadata-aware root-cause 7B

The GPU artifact. A small (7B), local, private model that distills DataHub context —
lineage semantics, freshness SLAs, glossary rules — into root-cause reasoning. The
point is not "a bigger model"; it's a **cheaper, local, zero-egress** model that beats
a generic API model on the cases that need context, and whose weights we can open.

## Pipeline

```
scenarios (bench/scenarios.py)  ->  make_dataset.py  ->  train_lora.py  ->  vllm serve  ->  bench/run.py
        synthetic, with GT              SFT JSONL          LoRA adapter       OpenAI API      leaderboard
```

Training reuses the **exact** prompt format the bench evaluates on (from
`bench/solvers.py`), so there's no train/serve skew. Train and eval use different seeds
(train=7, bench=42) to reduce leakage.

## Run (on the GPU box)

```bash
pip install "transformers>=4.44" "peft>=0.12" "trl>=0.9" "datasets>=2.20" accelerate bitsandbytes vllm

# 1. data
python training/make_dataset.py --n 4000 --out training/data

# 2. fine-tune (single L40S/A100; add --qlora for 24 GB cards)
python training/train_lora.py --data training/data --out training/out/agentsmeristem-7b

# 3. serve
vllm serve training/out/agentsmeristem-7b --port 8000

# 4. evaluate against the baselines
BENCH_LOCAL_URL=http://localhost:8000/v1 BENCH_LOCAL_MODEL=agentsmeristem-7b \
  BENCH_LLM=1 OPENAI_API_KEY=sk-... python bench/run.py
```

## What "winning" looks like

The signal-only baseline already aces the *clean* buckets and collapses on *noisy*
(see `bench/leaderboard.md`). The target for the fine-tuned model:

- **Recover the noisy buckets** (freshness-SLA and derived-defect/date-swap) that a
  signal-only rule can't, by using the injected DataHub context.
- **Match or beat GPT-4o-mini-with-context** at ~1/100th the params, running locally
  with zero data egress — the headline for the write-up.

Report `agentsmeristem-7b (ctx)` next to `gpt-4o-mini (ctx)` and `gpt-4o-mini (no-ctx)`;
the gap between the two GPT rows is the **context ablation**, and the 7B vs GPT gap is
the **distillation** result.

## Plugging the model into the product

The served endpoint is an OpenAI-compatible API. `RootCauseEngine(model=<url>)` is the
integration point for an LLM-backed diagnosis path (used when the deterministic
detectors are ambiguous — exactly the noisy cases). The bench's `LLMSolver` is the
reference client for that call.

## Artifacts to publish

- `training/out/agentsmeristem-7b` LoRA adapter → Hugging Face (open weights)
- `training/data/*.jsonl` → the synthetic dataset (open data)
- `bench/leaderboard.md` → the public benchmark result

Model weights and `training/out/` are git-ignored; publish weights to HF and link them.
