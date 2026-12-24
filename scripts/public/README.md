# Public kylc.ru deployment

Run all commands from the repository root unless noted otherwise. This setup
publishes the ClearML MLOps 6–7 stack through Nginx Proxy Manager (NPM) on
`kylc.ru`. Ports stay the same as in the local setup: 8080, 8008, 8081, 8082,
8501.

## NPM proxy targets

ClearML strictly requires the subdomain labels `app`, `api`, and `files`.
Do not use alternate names such as `clearml.*` or `clearml-api.*`.

| Public URL | NPM forward hostname/IP | Forward port | Scheme | Backend |
| --- | --- | --- | --- | --- |
| `https://app.clearml.kylc.ru` | `192.168.100.131` | `8080` | `http` | ClearML Web UI (`webserver`) |
| `https://api.clearml.kylc.ru` | `192.168.100.131` | `8008` | `http` | ClearML API (`apiserver`) |
| `https://files.clearml.kylc.ru` | `192.168.100.131` | `8081` | `http` | ClearML Fileserver (`fileserver`) |
| `https://clearml-serving.kylc.ru` | `192.168.100.131` | `8082` | `http` | ClearML Serving inference |
| `https://mlops-demo.kylc.ru` | `192.168.100.131` | `8501` | `http` | Streamlit demo app |

Do not expose MongoDB, Redis, Elasticsearch, or the Docker socket through NPM.

### Required NPM settings

Create one Proxy Host per row above with:

- **Domain Names**: exact hostname from the table, no path.
- **Scheme**: `http`; **Forward Hostname / IP** and **Forward Port** from the
  table.
- **Websockets Support**: enabled (required for ClearML Web UI and API).
- **Force SSL**: enabled; also enable HTTP/2 and HSTS if desired.
- **SSL Certificate**: request a Let's Encrypt certificate for each hostname
  (or use an existing wildcard certificate for `*.clearml.kylc.ru` and
  `kylc.ru`). Verify the certificates are valid and not expired.
- **Advanced / Custom Nginx Configuration** for `app`, `api`, and `files`:
  allow large artifact and dataset uploads, e.g.
  `client_max_body_size 0;`,
  `proxy_request_buffering off;`,
  `proxy_read_timeout 3600s;`,
  `proxy_send_timeout 3600s;`.
- Optional but recommended for `app`, `api`, `files`, and
  `clearml-serving`: `proxy_buffering off;` for large transfers and
  streaming responses.

## Secrets and credentials

Fixed-user passwords must never be committed to git, printed in logs/reports,
or left in shell history. Store the rendered config and secret files outside
version control with restricted permissions:

- Rendered config: `scripts/public/generated/apiserver.conf`, mode `600`
  (directory `scripts/public/generated/` is ignored by git).
- Operational secrets directory on the VM: `/home/kylc/mlops-secrets/` mode
  `700`, credential files mode `600`.

The renderer reads `CLEARML_ADMIN_USER` (default `kylc`),
`CLEARML_ADMIN_PASSWORD` (required), `CLEARML_TEACHER_USER` (default
`teacher`), and `CLEARML_TEACHER_PASSWORD` (required). It fails fast when a
password is missing and never prints passwords. The rendered config contains:

- `auth.cookies`: `domain: ".clearml.kylc.ru"`, `secure: true`,
  `httponly: true`, `max_age: 43200`;
- `auth.fixed_users`: enabled, non-hashed, with the two fixed users;
- public fileserver URL `https://files.clearml.kylc.ru`.

## Run order

### 1. Render the public apiserver config

```bash
export CLEARML_ADMIN_USER=kylc
export CLEARML_TEACHER_USER=teacher
# Read passwords from secret files or a password manager; do not echo them.
export CLEARML_ADMIN_PASSWORD="$(cat /home/kylc/mlops-secrets/admin-password)"
export CLEARML_TEACHER_PASSWORD="$(cat /home/kylc/mlops-secrets/teacher-password)"

python3 scripts/public/render-apiserver-config.py
chmod 600 scripts/public/generated/apiserver.conf
stat -c '%a %n' scripts/public/generated/apiserver.conf   # expect 600
```

Rerun the renderer after changing a password, then restart `apiserver`
(`docker restart clearml-apiserver`).

### 2. Start ClearML core with the public override

```bash
./scripts/public/start-clearml-public.sh
```

This uses `docker/docker-compose.yaml` plus
`scripts/public/docker-compose.public.yaml`, which points `apiserver` and
`webserver` fileserver URLs to `https://files.clearml.kylc.ru`, sets
`WEBSERVER__fileBaseUrl: "https://files.clearml.kylc.ru/"` and
`WEBSERVER__useFilesProxy: "true"`, and mounts the generated mode-600
`apiserver.conf` read-only.

### 3. Verify local and public endpoints

```bash
docker compose -f docker/docker-compose.yaml -f scripts/public/docker-compose.public.yaml ps
curl -fsS http://127.0.0.1:8008/debug.ping
curl -sS -o /dev/null -w 'web HTTP %{http_code}\n' http://127.0.0.1:8080/
curl -sS -o /dev/null -w 'files HTTP %{http_code}\n' http://127.0.0.1:8081/

curl -fsS https://api.clearml.kylc.ru/debug.ping
curl -sS -o /dev/null -w 'app HTTP %{http_code}\n' https://app.clearml.kylc.ru/
curl -sS -o /dev/null -w 'files HTTP %{http_code}\n' https://files.clearml.kylc.ru/
```

### 4. Create API credentials and configure the SDK

Log in to `https://app.clearml.kylc.ru` with a fixed user, or create API
credentials with HTTP basic auth of a fixed user:

```bash
curl -fsS -u "${CLEARML_ADMIN_USER}:${CLEARML_ADMIN_PASSWORD}" \
  -X POST "https://api.clearml.kylc.ru/auth.create_credentials" \
  -H "Content-Type: application/json" \
  -d '{"description": "kylc admin"}'
```

Write `~/clearml.conf` (mode `600`) using the public URLs:

```hocon
api {
    web_server: https://app.clearml.kylc.ru
    api_server: https://api.clearml.kylc.ru
    files_server: https://files.clearml.kylc.ru
    credentials {
        access_key: "<access-key>"
        secret_key: "<secret-key>"
    }
}
```

Do not commit `~/clearml.conf` or API keys.

### 5. Start the public agent

```bash
export CLEARML_API_ACCESS_KEY=<access-key>
export CLEARML_API_SECRET_KEY=<secret-key>
./scripts/public/start-agent-public.sh
```

The container uses public URL environment variables
(`CLEARML_API_HOST=https://api.clearml.kylc.ru`,
`CLEARML_WEB_HOST=https://app.clearml.kylc.ru`,
`CLEARML_FILES_HOST=https://files.clearml.kylc.ru`) and joins the `services`
queue as `clearml-services`.

### 6. Serving and Streamlit

Create the Serving controller, configure `sentiment_analyze` auto-update, and
add the technical `healthcheck` endpoint as described in
`scripts/local/README.md`. Use the public URLs in `~/clearml.conf` and
`mlops-example/.venv/bin/clearml-serving`.

Serving 1.3.5 healthcheck workaround: with only `model auto-update`, the
control task's `endpoints` config stays empty and the inference sync thread
dies with `ZeroDivisionError` in `_update_serving_plot()`. Add a manual
endpoint before starting inference (run from `mlops-example/` so
`.venv/bin/clearml-serving` resolves):

```bash
(
  cd mlops-example
  .venv/bin/clearml-serving --id "$SERVING_ID" model add \
    --engine sklearn --endpoint healthcheck \
    --model-id "$MODEL_ID" --version 1
)
```

Then start inference:

```bash
./scripts/public/start-serving-public.sh
```

This keeps the local serving base URL semantics
(`CLEARML_DEFAULT_BASE_SERVE_URL=http://127.0.0.1:8082/serve`) and publishes
port `8082`. `sentiment_analyze` remains the endpoint used by the app.

Run Streamlit on port `8501` with the internal serving URL:

```bash
(
  cd mlops-example
  export MODEL_API_URL=http://127.0.0.1:8082/serve/sentiment_analyze/<version>
  streamlit run app.py --server.port 8501
)
```

### 7. Verify public Serving and Streamlit

```bash
curl -X POST "https://clearml-serving.kylc.ru/serve/sentiment_analyze/<version>" \
  -H "Content-Type: application/json" \
  -d '{"text": "A wonderful book, I loved every page."}'

curl -sS -o /dev/null -w 'demo HTTP %{http_code}\n' https://mlops-demo.kylc.ru/
```

Expected serving response: `{"y":[1]}` (negative) or `{"y":[2]}` (positive).

## VM restart order

After a VM reboot or Docker restart, bring the stack up in this order:

1. ClearML core and dependencies: `./scripts/public/start-clearml-public.sh`;
   wait for `curl -fsS http://127.0.0.1:8008/debug.ping`.
2. ClearML agent: `./scripts/public/start-agent-public.sh`.
3. Serving inference (after the controller and `healthcheck` endpoint exist):
   `./scripts/public/start-serving-public.sh`.
4. Streamlit demo on port `8501` with `MODEL_API_URL` pointing to internal
   Serving.

Containers use `restart: unless-stopped`, but verify each step if they were
stopped manually. Never run `docker compose down -v`; it deletes the ClearML
data volumes.

## Safety

- Do not commit real passwords, API keys, secret keys, or `~/clearml.conf`.
- Keep local workflow scripts under `scripts/local/` unchanged and working.
- ClearML public URLs must use the `app`, `api`, and `files` subdomains under
  `clearml.kylc.ru`; auth cookies are scoped to `.clearml.kylc.ru`.
