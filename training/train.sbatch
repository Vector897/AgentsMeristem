#!/bin/bash
#SBATCH --job-name=mrstm7b
#SBATCH --partition=gpu-l40s
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=08:00:00
#SBATCH --output=logs/train_%j.log
#SBATCH --error=logs/train_%j.err

# LoRA fine-tune + benchmark the metadata-aware root-cause 7B.
# Submit from ~/sharedscratch/Datahub:  sbatch training/train.sbatch

set -e
source /mnt/scratch/users/3051574m/miniconda3/etc/profile.d/conda.sh
conda activate meristem

export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
export HF_HOME=/users/3051574m/sharedscratch/Datahub/hf_cache
export HF_HUB_OFFLINE=1          # model is pre-cached; don't touch the network on the node
export TRANSFORMERS_OFFLINE=1
cd /users/3051574m/sharedscratch/Datahub

echo "===== node $(hostname) | gpu $CUDA_VISIBLE_DEVICES | $(date) ====="
nvidia-smi || true

# 1. Full-scale training data (bench uses seed 42; training uses seed 7 — disjoint).
python training/make_dataset.py --n 4000 --out training/data

# 2. Fine-tune Qwen2.5-Coder-7B with LoRA.
python training/train_lora.py \
  --data training/data \
  --out training/out/agentsmeristem-7b \
  --epochs 3

# 3. Evaluate on the benchmark and append the row to bench/leaderboard.md.
python training/eval_cluster.py --adapter training/out/agentsmeristem-7b

echo "===== done $(date) ====="
