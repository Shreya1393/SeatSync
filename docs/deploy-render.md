# Deploying SeatSync to Render (free tier)

`render.yaml` describes four resources: a Postgres database, a Key Value (Redis-compatible) instance, the API as a Docker web service, and the frontend as a static site.

## Before you start

1. Push the repository to GitHub and make sure CI is green. The Blueprint uses `autoDeployTrigger: checksPass`, so Render only deploys commits whose checks pass.
2. Commit `frontend/package-lock.json`. Both CI and the Render build run `npm ci`.
3. A Render workspace can have one free Postgres and one free Key Value instance. Delete older free ones first if you have them.

## Deploy

1. In the Render dashboard choose **New > Blueprint**, connect the repository and select `render.yaml`.
2. Render asks for `ADMIN_EMAIL` and `ADMIN_PASSWORD` (the password needs 8 or more characters). Enter the admin login you want for the demo.
3. Apply. The first build takes several minutes. When it finishes, open the API service and check that `/health` returns `{"status":"ok", ...}`.
4. Open the static site. Search should list demo venues, because `BOOTSTRAP_DEMO_DATA=true` seeds them on first start.

## If the URLs differ from the defaults

The Blueprint assumes `https://seatsync-api.onrender.com` and `https://seatsync-web.onrender.com`. If Render added a suffix because a name was taken:

1. Set `CORS_ORIGINS` on the API service to the real static-site URL.
2. Set `VITE_API_URL` on the static site to the real API URL, then trigger a manual deploy. The value is baked into the bundle at build time.

## What the free tier changes

| Limit | Effect on SeatSync |
|---|---|
| Web services sleep after 15 idle minutes, about a minute to wake | The frontend sends a `/health` request on load to wake the API early |
| No free background workers | The worker and beat run inside the API container (`RUN_EMBEDDED_WORKER=true`), so outbox dispatch, email, webhooks and the hold sweeper pause while it sleeps. Pending outbox rows are delivered after it wakes, so nothing is lost |
| No shell, no one-off jobs, no pre-deploy command | `backend/scripts/render_start.sh` runs migrations and `python -m app.bootstrap` at every start. Bootstrap is idempotent and tops up future demo slots when they run low |
| Free Postgres expires after 30 days (14-day grace) | Upgrade the database, or point `DATABASE_URL` at another host. Plain `postgresql://` URLs and `sslmode=` are converted automatically |
| Free Key Value is in-memory, 25 MB, 50 connections | A restart loses holds, cached searches, rate-limit buckets and denylisted tokens. Capacity is still protected by the database claim, so nothing can be overbooked |
| Outbound SMTP on ports 25, 465 and 587 is blocked | Keep `EMAIL_BACKEND=console` (emails appear in the logs) or use a provider on port 2525, such as Mailtrap |
| 750 free instance hours per month | One always-on service fits in a 31-day month. Static sites do not count |

## Keeping the demo awake (optional)

Add a repository variable `DEMO_API_URL` (Settings > Secrets and variables > Actions > Variables) with the API URL. `.github/workflows/keep-warm.yml` then pings `/health` every 10 minutes. This also keeps the embedded worker running. GitHub disables scheduled workflows after 60 days without repository activity.

## Upgrading to a real worker

On a paid plan, add `type: worker` services running `celery -A app.worker.celery_app worker` and `celery ... beat` from the same Docker image, set `RUN_EMBEDDED_WORKER=false` on the API, and move migrations to `preDeployCommand: alembic upgrade head`.

## Troubleshooting

- **Browser shows CORS errors**: `CORS_ORIGINS` must exactly match the static-site origin, with no trailing slash.
- **Search works but login fails with a network error**: `VITE_API_URL` was baked in wrongly. Fix it and redeploy the static site.
- **API restarts in a loop**: open the service logs. `migrations failed after 10 attempts` means the database URL or network is wrong. A `JWT_SECRET must be a strong value` error means the variable was overwritten with a short value.
- **No demo data**: confirm `BOOTSTRAP_DEMO_DATA` is `true` and look for `[bootstrap]` lines in the start-up logs.
- **Admin cannot log in**: bootstrap only creates the account, or promotes an existing user. It does not change an existing user's password.
