#!/usr/bin/env bash
set -euo pipefail

: "${CLEARML_HOST_IP:?CLEARML_HOST_IP is required}"
: "${CLEARML_API_ACCESS_KEY:?CLEARML_API_ACCESS_KEY is required}"
: "${CLEARML_API_SECRET_KEY:?CLEARML_API_SECRET_KEY is required}"

docker run -d \
  --name clearml-agent-services \
  --network clearml_bagel \
  --restart unless-stopped \
  -e CLEARML_API_HOST="http://${CLEARML_HOST_IP}:8008" \
  -e CLEARML_WEB_HOST="http://${CLEARML_HOST_IP}:8080" \
  -e CLEARML_FILES_HOST="http://${CLEARML_HOST_IP}:8081" \
  -e CLEARML_API_ACCESS_KEY="${CLEARML_API_ACCESS_KEY}" \
  -e CLEARML_API_SECRET_KEY="${CLEARML_API_SECRET_KEY}" \
  -e CLEARML_AGENT_UPDATE_VERSION="==4.0.17" \
  -e CLEARML_AGENT_DEFAULT_BASE_DOCKER=python:3.11.13-slim-bookworm \
  -e CLEARML_AGENT_EXTRA_DOCKER_ARGS="--network clearml_bagel" \
  -e CLEARML_AGENT_DOCKER_HOST_MOUNT="${HOME}/.clearml-agent:/root/.clearml" \
  -e CLEARML_WORKER_ID=clearml-services \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v "${HOME}/.clearml-agent:/root/.clearml" \
  clearml/clearml-agent-services:latest
