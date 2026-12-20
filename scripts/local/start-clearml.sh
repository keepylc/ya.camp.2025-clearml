#!/usr/bin/env bash
set -euo pipefail

: "${CLEARML_HOST_IP:?CLEARML_HOST_IP is required}"

docker compose \
  -f docker/docker-compose.yaml \
  -f scripts/local/docker-compose.local.yaml \
  up -d apiserver webserver fileserver
