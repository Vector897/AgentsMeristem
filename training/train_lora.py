"""LoRA fine-tune Qwen2.5-Coder-7B into a metadata-aware root-cause model.

Runs on a single 24-48 GB GPU (L40S / A100). This is the GPU artifact: a small,
local, private model that distills DataHub context (lineage semantics, SLAs, glossary
rules) into root-cause reasoning — instead of "just calling a bigger API model."

Prereqs (on the GPU box):
  pip install "transformers>=4.44" "peft>=0.12" "trl>=0.9" "datasets>=2.20" accelerate bitsandbytes
  python training/make_dataset.py --n 4000 --out training/data

Run:
  python training/train_lora.py --data training/data --out training/out/agentsmeristem-7b

Serve (for the bench / engine):
  vllm serve training/out/agentsmeristem-7b --port 8000
  BENCH_LOCAL_URL=http://localhost:8000/v1 python bench/run.py
"""
from __future__ import annotations

import argparse
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="Qwen/Qwen2.5-Coder-7B-Instruct")
    ap.add_argument("--data", default=str(Path(__file__).parent / "data"))
    ap.add_argument("--out", default=str(Path(__file__).parent / "out" / "agentsmeristem-7b"))
    ap.add_argument("--epochs", type=float, default=3.0)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--max-len", type=int, default=2048)
    ap.add_argument("--qlora", action="store_true", help="4-bit QLoRA to fit smaller GPUs")
    args = ap.parse_args()

    import torch
    from datasets import load_dataset
    from peft import LoraConfig
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from trl import SFTConfig, SFTTrainer

    tok = AutoTokenizer.from_pretrained(args.base)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    quant = None
    if args.qlora:
        quant = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16,
            bnb_4bit_use_double_quant=True,
        )

    model = AutoModelForCausalLM.from_pretrained(
        args.base,
        quantization_config=quant,
        torch_dtype=torch.bfloat16,
        device_map="auto",
    )

    lora = LoraConfig(
        r=args.rank,
        lora_alpha=args.rank * 2,
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    )

    data = load_dataset(
        "json",
        data_files={
            "train": str(Path(args.data) / "train.jsonl"),
            "validation": str(Path(args.data) / "val.jsonl"),
        },
    )

    cfg = SFTConfig(
        output_dir=args.out,
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch,
        gradient_accumulation_steps=2,
        learning_rate=args.lr,
        lr_scheduler_type="cosine",
        warmup_ratio=0.03,
        logging_steps=20,
        eval_strategy="epoch",
        save_strategy="epoch",
        bf16=True,
        max_seq_length=args.max_len,
        packing=False,
        report_to="none",
    )

    trainer = SFTTrainer(
        model=model,
        args=cfg,
        train_dataset=data["train"],
        eval_dataset=data["validation"],
        peft_config=lora,
        processing_class=tok,
    )
    trainer.train()
    trainer.save_model(args.out)
    tok.save_pretrained(args.out)
    print(f"Saved LoRA adapter + tokenizer to {args.out}")


if __name__ == "__main__":
    main()
