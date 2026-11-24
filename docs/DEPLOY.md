# Deploying PROVENANCE

PROVENANCE ships as one Docker image that serves the API and the web UI on `$PORT` (default 8000)
and keeps its state in `/data` (SQLite run history and uploaded projects).

**Read this first.** Verification runs the code under test inside the container. Anyone who can
reach the app can upload a ZIP and execute Python on your instance. For any deployment reachable
from the internet:

- set `PROVENANCE_BASIC_AUTH=<user>:<long random password>`;
- give the service no secrets it does not need (only `GROQ_API_KEY`, and only if you want repair
  suggestions);
- keep `APP_ENV=production` (the image default), which disables changing the key over HTTP.

Free tiers change often. The steps below were written for the plans available in late 2026; check
the provider's current limits before you start.

## 0. Check the image locally

```bash
docker compose up --build
curl http://localhost:8000/api/health
# {"status":"healthy", ... "checks":{"database":"ok","z3":"ok (...)","hypothesis":"ok (...)","frontend":"ok"}}
```

The same check runs in CI on every push (`docker` job in `.github/workflows/ci.yml`).

## Option A: Render (free web service, Docker)

Render builds the Dockerfile straight from GitHub and sets `PORT` for you.

1. Push the repository to GitHub (a private repo works).
2. In the Render dashboard choose **New → Web Service** and connect the repository.
3. Settings:
   - **Runtime:** Docker (Render detects the `Dockerfile`)
   - **Instance type:** Free
   - **Health check path:** `/api/health`
4. Under **Environment** add:

   | Key | Value |
   |---|---|
   | `PROVENANCE_BASIC_AUTH` | `demo:<long random password>` |
   | `GROQ_API_KEY` | your key (optional) |
   | `LOG_FORMAT` | `json` |

5. Click **Create Web Service** and wait for the first build (5-8 minutes; Z3 is a large wheel).
6. Open the `.onrender.com` URL, sign in with the Basic auth credentials and run the
   order-service demo from the Workstation.

Limits on the free plan:

- The service sleeps after a period without traffic; the first request afterwards takes up to a
  minute.
- The free plan has no persistent disk, so `/data` (run history and uploads) is wiped on every
  deploy or restart. The demo projects and the recorded benchmark are part of the image and always
  come back. Attach a paid disk at `/data` if you need history to survive.

## Option B: Hugging Face Spaces (Docker Space)

Spaces gives a free CPU container and expects the app on port 7860.

1. Create a new Space, choose **Docker** as the SDK and **Private** visibility if you prefer.
2. Push this repository to the Space's git remote (or link the GitHub repo).
3. In **Settings → Variables and secrets** add:
   - `PORT` = `7860`
   - `PROVENANCE_BASIC_AUTH` = `demo:<long random password>` (as a secret)
   - `GROQ_API_KEY` (optional, as a secret)
4. Add this block to the top of `README.md` in the Space copy only (Spaces reads it as config):

   ```yaml
   ---
   title: PROVENANCE
   sdk: docker
   app_port: 7860
   ---
   ```

5. The Space builds and starts automatically. Storage is ephemeral, as on Render's free plan.

## Option C: any VM with Docker

On a small VM (for example an always-free cloud instance):

```bash
git clone <your-repo-url> provenance && cd provenance
cat > .env <<'EOF'
PROVENANCE_BASIC_AUTH=demo:change-me
GROQ_API_KEY=
EOF
# edit both values before starting
docker compose up -d --build
```

The compose file keeps `/data` on a named volume, drops all Linux capabilities, sets
`no-new-privileges` and limits memory to 1 GB and processes to 256. Put a reverse proxy with TLS
(Caddy, nginx) in front of port 8000; the container starts uvicorn with `--proxy-headers`.

## Configuration reference

All settings are environment variables; the full list with defaults is in the README. The ones
that matter for a deployment:

| Variable | Recommended | Why |
|---|---|---|
| `APP_ENV` | `production` | JSON logs; runtime key changes disabled |
| `PROVENANCE_BASIC_AUTH` | `user:password` | Keeps strangers from running code on your instance |
| `PROVENANCE_MAX_EXECUTION_TIMEOUT_S` | `60` or lower | Upper bound per verification method |
| `PROVENANCE_MAX_REQUEST_BYTES` | default | Rejects oversized uploads with HTTP 413 |
| `PROVENANCE_CORS_ORIGINS` | empty | The UI is served from the same origin |
| `GROQ_API_KEY` | optional | Repair suggestions only; verification works without it |

## Operating it

- **Health:** `GET /api/health` returns 200 when the database, Z3 and Hypothesis are usable and
  503 otherwise. The Docker `HEALTHCHECK` calls it every 30 seconds.
- **Logs:** one JSON line per API request with `request_id`, `method`, `path`, `status` and
  `duration_ms`. The same ID is returned in the `X-Request-ID` response header.
- **Backups:** copy `/data/provenance.db` and `/data/imported/` from the volume.
- **Upgrades:** rebuild the image and restart; the SQLite schema is created on start-up if missing.
