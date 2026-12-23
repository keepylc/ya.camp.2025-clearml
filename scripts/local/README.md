# Local ClearML workflow

Run all commands from the repository root unless noted otherwise. Docker must be
running, and `mlops-example/data/train.csv` must contain the Amazon Reviews
training data.

## Required environment

```bash
export CLEARML_HOST_IP=<host-ip-reachable-from-containers>
export CLEARML_API_ACCESS_KEY=<access-key>
export CLEARML_API_SECRET_KEY=<secret-key>
export SERVING_ID=<serving-controller-id>   # only for start-serving.sh
export MODEL_ID=<published_output_model_id>
```

Never commit real credentials. Keep them in your shell or an untracked env file.

## 1. Start ClearML API, Web and Files

```bash
./scripts/local/start-clearml.sh
```

This uses `docker/docker-compose.yaml` plus
`scripts/local/docker-compose.local.yaml`, which points the fileserver URLs at
`http://${CLEARML_HOST_IP}:8081`.

## 2. Configure the ClearML SDK

Back up any existing `~/clearml.conf`, then create it with the local servers and
your credentials (or run `clearml-init`):

```hocon
api {
    web_server: http://<host-ip>:8080
    api_server: http://<host-ip>:8008
    files_server: http://<host-ip>:8081
    credentials {
        access_key: "<access-key>"
        secret_key: "<secret-key>"
    }
}
```

## 3. Start the ClearML Agent

```bash
./scripts/local/start-agent.sh
```

The agent joins the `services` queue as `clearml-services`.

## 4. Create the Python environment

```bash
cd mlops-example
uv venv --clear --python 3.11 .venv
source .venv/bin/activate
uv pip install -e . streamlit requests
cd ..
```

## 5. Upload dataset versions

```bash
python scripts/local/upload_datasets.py
```

Creates `Amazon reviews demo dataset` versions `1.0` (rows 0-49,999) and `1.1`
(rows 50,000-99,999, parented to `1.0`) in project `Amazon reviews demo`.

## 6. Prepare train/test datasets

```bash
python mlops-example/2.train_test_split.py
```

Runs the `DataPrepare` pipeline on the agent and creates versions `1.1.1`,
`1.1.2` and `1.1.3`.

## 7. Run training

```bash
python mlops-example/3.tf_idf.py
```

The task is enqueued to `services` and produces the
`TF-IDF Vectorize BernoulliNB` model.

## 8. Create and start Serving

```bash
clearml-serving create --name "Amazon Reviews"
export SERVING_ID=<id-printed-by-create>
```

Publish the trained OutputModel in the ClearML UI and set `MODEL_ID` to its ID,
then configure auto-update:

```bash
clearml-serving --id "$SERVING_ID" model auto-update \
  --engine sklearn \
  --endpoint sentiment_analyze \
  --published \
  --project "Amazon reviews demo" \
  --name "TF-IDF Vectorize BernoulliNB" \
  --max-versions 5 \
  --preprocess mlops-example/mlops_example/preprocessing.py
```

Before starting inference, add the technical `healthcheck` endpoint. Run this
from `mlops-example/` so `.venv/bin/clearml-serving` resolves:

```bash
(
  cd mlops-example
  .venv/bin/clearml-serving --id "$SERVING_ID" model add --engine sklearn --endpoint healthcheck --model-id "$MODEL_ID" --version 1
)
```

Then start inference from the repository root:

```bash
./scripts/local/start-serving.sh
```

If inference was already running, restart it after adding the endpoint:

```bash
docker restart clearml-serving-inference
```

`healthcheck` is a technical endpoint required by a ClearML Serving 1.3.5
startup bug: with only `model auto-update`, the control task's `endpoints`
config stays empty and the inference sync thread dies with `ZeroDivisionError`
in `_update_serving_plot()`. A manual endpoint keeps `endpoints` non-empty.
`sentiment_analyze` remains the endpoint used by the app.

## 9. Start Streamlit

```bash
(
  cd mlops-example
  export MODEL_API_URL=http://localhost:8082/serve/sentiment_analyze/<version>
  streamlit run app.py --server.port 8501
)
```

Open http://localhost:8501.

## Verification

```bash
docker compose -f docker/docker-compose.yaml -f scripts/local/docker-compose.local.yaml ps
curl -sS "http://${CLEARML_HOST_IP}:8008/debug.ping"
curl -sS -o /dev/null -w 'web HTTP %{http_code}\n' "http://${CLEARML_HOST_IP}:8080/"
curl -sS -o /dev/null -w 'files HTTP %{http_code}\n' "http://${CLEARML_HOST_IP}:8081/"
docker logs clearml-agent-services
clearml-serving --id "$SERVING_ID" model list
curl -X POST "http://localhost:8082/serve/sentiment_analyze/<version>" \
  -H "Content-Type: application/json" \
  -d '{"text": "A wonderful book, I loved every page."}'
cd mlops-example && streamlit run app.py --server.port 8501
```

Expected serving response: `{"y":[1]}` (negative) or `{"y":[2]}` (positive).

## Safety

- Do not commit API keys, secret keys, or `~/clearml.conf`.
- Do not run `docker compose down -v`; it deletes the ClearML data volumes.