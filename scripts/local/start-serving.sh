#!/usr/bin/env bash
set -euo pipefail

: "${CLEARML_HOST_IP:?CLEARML_HOST_IP is required}"
: "${CLEARML_API_ACCESS_KEY:?CLEARML_API_ACCESS_KEY is required}"
: "${CLEARML_API_SECRET_KEY:?CLEARML_API_SECRET_KEY is required}"
: "${SERVING_ID:?SERVING_ID is required}"

docker run -d \
  --name clearml-serving-inference \
  --network clearml_bagel \
  --restart unless-stopped \
  -p 8082:8080 \
  -e CLEARML_API_HOST="http://${CLEARML_HOST_IP}:8008" \
  -e CLEARML_WEB_HOST="http://${CLEARML_HOST_IP}:8080" \
  -e CLEARML_FILES_HOST="http://${CLEARML_HOST_IP}:8081" \
  -e CLEARML_API_ACCESS_KEY="${CLEARML_API_ACCESS_KEY}" \
  -e CLEARML_API_SECRET_KEY="${CLEARML_API_SECRET_KEY}" \
  -e CLEARML_SERVING_TASK_ID="${SERVING_ID}" \
  -e CLEARML_DEFAULT_BASE_SERVE_URL=http://127.0.0.1:8082/serve \
  -e CLEARML_ENABLE_ENDPOINT_TELEMETRY=0 \
  -e "CLEARML_EXTRA_PYTHON_PACKAGES=nltk==3.9.1 polars>=1.31.0,<2 scikit-learn==1.2.2 numpy==1.26.4 pandas>=2.3,<3" \
  clearml/clearml-serving-inference:latest
