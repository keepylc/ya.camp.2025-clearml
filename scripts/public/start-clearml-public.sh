#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CONFIG_FILE="${REPO_ROOT}/scripts/public/generated/apiserver.conf"

if [[ ! -s "${CONFIG_FILE}" ]]; then
  echo "error: ${CONFIG_FILE} is missing or empty." >&2
  echo "Render it first with scripts/public/render-apiserver-config.py; see scripts/public/README.md for credentials/env-file setup." >&2
  exit 1
fi

cd "${REPO_ROOT}"
docker compose \
  -f docker/docker-compose.yaml \
  -f scripts/public/docker-compose.public.yaml \
  up -d apiserver webserver fileserver
