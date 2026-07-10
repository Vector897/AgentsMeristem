#!/usr/bin/env bash
# Load a static-assets "script dataset" (nyc-taxi, healthcare) into local DataHub.
#
# These are NOT registry datapacks: each ships a SQLite .db + ingest.yaml + add_*.py.
# Source: https://github.com/datahub-project/static-assets/tree/main/datasets
# Sparse-clone the dataset dir, then point this script at it.
#
# Run in a Linux container to: dodge the Windows drive-letter bug, pull the
# sqlalchemy plugin the SQLite source needs, and reach the host GMS.
#
# Usage: bash scripts/load-dataset.sh /path/to/static-assets/datasets/nyc-taxi
set -euo pipefail

DIR="${1:?path to a dataset dir (must contain ingest.yaml)}"
GMS_VERSION="${GMS_VERSION:-1.5.0.6}"   # match the running GMS server

echo "Loading dataset from ${DIR} via container (CLI ${GMS_VERSION}) ..."
docker run --rm \
  -v "${DIR}:/src:ro" \
  --add-host host.docker.internal:host-gateway \
  -e DATAHUB_TELEMETRY_ENABLED=false \
  python:3.11-slim bash -lc "
    set -e
    pip install -q 'acryl-datahub[sqlalchemy]==${GMS_VERSION}'
    cp -r /src /work && cd /work
    sed -i 's#localhost:8080#host.docker.internal:8080#g' *.yaml *.py
    for y in ingest*.yaml; do echo \"-- ingest \$y\"; python -m datahub ingest -c \"\$y\"; done
    python add_lineage.py --all 2>/dev/null || python add_lineage.py
    python add_metadata.py --all 2>/dev/null || python add_metadata.py
  "
echo "Done."
