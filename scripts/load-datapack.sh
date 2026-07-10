#!/usr/bin/env bash
# Load a DataHub datapack into the local quickstart via a Linux container.
#
# Why a container: the DataHub file source on Windows parses the "C:" drive letter
# as a URI scheme and dies with `KeyError: Did not find a registered class for c`.
# Running the CLI in a Linux container (Linux paths, Python 3.11) sidesteps that
# and the "Python 3.13 not tested" warning in one move. It reaches the host GMS via
# host.docker.internal.
#
# Usage: bash scripts/load-datapack.sh [pack-name]   (default: showcase-ecommerce)
set -euo pipefail

PACK="${1:-showcase-ecommerce}"
GMS_VERSION="${GMS_VERSION:-1.5.0.6}"   # must match the running GMS server

echo "Loading datapack '$PACK' via container (CLI ${GMS_VERSION}) ..."
docker run --rm \
  -e DATAHUB_GMS_URL=http://host.docker.internal:8080 \
  -e DATAHUB_TELEMETRY_ENABLED=false \
  --add-host host.docker.internal:host-gateway \
  python:3.11-slim \
  bash -lc "pip install -q 'acryl-datahub==${GMS_VERSION}' && python -m datahub datapack load '${PACK}' --force"
