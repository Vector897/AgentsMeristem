#!/bin/bash
#SBATCH --job-name=mrstmho
#SBATCH --partition=gpu-l40s
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=00:40:00
#SBATCH --output=logs/evalho_%j.log
#SBATCH --error=logs/evalho_%j.err

# Evaluate an already-trained adapter on the benchmark (no retrain).
set -e
source /mnt/scratch/users/3051574m/miniconda3/etc/profile.d/conda.sh
conda activate meristem
export PYTHONUNBUFFERED=1
export HF_HOME=/users/3051574m/sharedscratch/Datahub/hf_cache
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
cd /users/3051574m/sharedscratch/Datahub
echo "node $(hostname) | $(date)"
python training/eval_cluster.py --adapter training/out/agentsmeristem-7b --holdout
echo "done $(date)"
