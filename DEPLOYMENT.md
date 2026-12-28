# Deployment Guide — Render (Backend, Free Tier) + Cloudflare Workers (Frontend)

This guide deploys the Django backend to **Render** (free web service) with a
**Neon PostgreSQL** database, and the React frontend to **Cloudflare Workers
static assets** (free). The Worker proxies `/api/*` and `/health/*` to Render,
so the browser stays on one origin. Session cookies and CSRF keep working
without extra setup.

Do not commit secrets. Set every value in the provider dashboards.

Backend URL: `https://firvefold-backend.onrender.com`

## 0. Before you deploy

Run the local checks from `backend/`:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
ruff check .
ruff format --check .
pytest
```

## 1. Neon database (already created)

1. Open your Neon project and copy the **pooled** connection string. It looks
   like `postgresql://user:password@host-pooler.region.aws.neon.tech/db?sslmode=require`.
2. Keep it secret. You will paste it into Render as `DATABASE_URL`.

The backend reads `DATABASE_URL` when it is set and uses PostgreSQL. When it is
empty it falls back to the local `DB_ENGINE`/`DB_*` MySQL settings.

## 2. Backend on Render (free web service)

1. Sign in to Render and choose **New → Web Service**.
2. Connect this repository.
3. Settings:
   - **Root Directory:** `backend`
   - **Runtime:** Python 3
   - **Build Command:**
     ```bash
     pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate
     ```
   - **Start Command:**
     ```bash
     gunicorn config.wsgi:application --bind 0.0.0.0:$PORT
     ```
   - **Instance Type:** Free
   - **Health Check Path:** `/health/`
4. Add these **Environment Variables**:

   | Variable | Value |
   |---|---|
   | `DJANGO_SETTINGS_MODULE` | `config.settings.production` |
   | `DJANGO_SECRET_KEY` | a long random string (new, not your local one) |
   | `DJANGO_DEBUG` | `False` |
   | `DJANGO_ALLOWED_HOSTS` | `firvefold-backend.onrender.com` |
   | `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://YOUR-WORKER-URL` |
   | `DATABASE_URL` | your Neon connection string (with `?sslmode=require`) |
   | `DB_CONN_MAX_AGE` | `0` (Neon closes idle connections; keep this at 0) |
   | `DEFAULT_CURRENCY` | `PHP` |
   | `DJANGO_TIME_ZONE` | `Asia/Manila` |
   | `PUBLIC_FORM_BASE_URL` | `https://firvefold-backend.onrender.com` |
   | `FRONTEND_FORM_BASE_URL` | `https://YOUR-WORKER-URL` |
   | `BREVO_API_KEY` | your Brevo API key |
   | `BREVO_SENDER_EMAIL` | your verified Brevo sender |
   | `EMAIL_FROM_NAME` | `FiveFold` |
   | `PROJECT_REQUIREMENTS_EMAIL` | the inbox that receives new requests |
   | `DJANGO_LOG_LEVEL` | `INFO` |

   Important:
   - `gunicorn` (`config.wsgi`) now defaults to `config.settings.production`, so
     the Render start command uses production settings even without
     `DJANGO_SETTINGS_MODULE`. Keep the variable set anyway for clarity.
   - `DJANGO_ALLOWED_HOSTS` takes hostnames. A pasted URL like
     `https://firvefold-backend.onrender.com/` is cleaned automatically.
   - `DJANGO_CSRF_TRUSTED_ORIGINS` accepts bare domains too; `https://` is
     added automatically.
   - `RENDER_EXTERNAL_HOSTNAME` is set by Render and added to `ALLOWED_HOSTS`
     automatically.
   - Leave `CORS_ALLOWED_ORIGINS` empty when you use the Cloudflare proxy. Set
     it to your Worker URL only if the browser calls the Render URL directly.
   - Change the environment variables and save; Render redeploys the service.

5. Deploy. The build command applies migrations to Neon.
6. Open `https://firvefold-backend.onrender.com/health/` and `/health/ready/`.
   Both must return `ok`.
7. Create the first administrator locally from `backend/` (the local `.env`
   points to Neon; no Render Shell is needed on the free plan):
   ```bash
   python manage.py createsuperuser
   ```
   A superuser gets the Administrator role automatically.

### Scheduled jobs on Render

Render free services sleep after about 15 minutes without traffic, and the
included Cron Jobs need a paid plan. To retry emails and send task reminders,
run the commands locally against Neon or from a free external scheduler:

```bash
python manage.py retry_email_deliveries
python manage.py send_due_date_reminders
```

Email delivery is stored in an outbox and retried safely, so a missed schedule
never loses an email.

### Cold starts (free tier)

The Render free web service sleeps after inactivity. The first request may take
30–60 seconds. The frontend shows a loading/wake page and polls `/health/`
until the server answers, then continues automatically.

## 3. Frontend on Cloudflare Workers (static assets)

The frontend is a Vite React single-page app. It calls `/api/v1` and `/health/`
on its own origin. The Worker script `frontend/worker/index.js` forwards those
paths to the Render backend and serves the built files from `dist/` for all
other paths. `frontend/wrangler.jsonc` enables the single-page app fallback
(`not_found_handling: single-page-application`) and makes the Worker run first
for `/api/*` and `/health/*`. Do **not** set `VITE_API_BASE_URL`.

Do not use `frontend/functions/` (Pages Functions) or a `_redirects` file for
`/* /index.html 200`. Workers static assets rejects that redirect as an
infinite loop. Use the Wrangler setting instead.

1. Push this repository to GitHub.
2. In the Cloudflare dashboard open **Workers & Pages → Create → Workers →
   Connect to Git** (or use your existing Worker connected to the repo).
3. Select the repository.
4. Build settings:
   - **Framework preset:** Vite (or None)
   - **Root directory:** `frontend`
   - **Build command:** `npm run build`
   - **Deploy command:** `npx wrangler deploy` (default)
5. Environment variables (Production):
   - `NODE_VERSION` = `22` (Vite 8 needs Node 20.19+ or 22.12+)
6. Keep the Worker name in `frontend/wrangler.jsonc` the same as your Cloudflare
   Worker name (`fivefold` by default). `BACKEND_URL` is set in that file; you
   can override it in the dashboard if needed.
7. Save and deploy. Open the Worker URL from Cloudflare.

8. On Render, set:
   - `DJANGO_CSRF_TRUSTED_ORIGINS=https://YOUR-WORKER-URL`
   - `FRONTEND_FORM_BASE_URL=https://YOUR-WORKER-URL`
   Save, then let Render redeploy. This is required for login and all
   POST/PATCH/DELETE requests.

Add any preview Worker URL to `DJANGO_CSRF_TRUSTED_ORIGINS`
(comma-separated) when you need to test a preview deployment.

### Optional: direct API calls instead of the Worker proxy

If you prefer the browser to call Render directly:

1. Set `VITE_API_BASE_URL=https://firvefold-backend.onrender.com/api/v1` in
   Cloudflare.
2. On Render set `CORS_ALLOWED_ORIGINS=https://YOUR-WORKER-URL`,
   `DJANGO_SESSION_COOKIE_SAMESITE=None`, and `DJANGO_CSRF_COOKIE_SAMESITE=None`.
3. Keep `DJANGO_CSRF_TRUSTED_ORIGINS=https://YOUR-WORKER-URL`.

The proxy setup above is simpler and avoids cross-site cookie rules.

## 4. Verify after deploy

1. Open the Worker site. The FiveFold loading page shows, then the home page.
2. Sign in through the workspace (`?workspace=1`). Check the browser keeps the
   session after a page reload.
3. Submit the public request form; the team gets notifications and email.
4. Confirm `https://firvefold-backend.onrender.com/health/ready/` reports
   `database: ok` (Neon connection works).

## 5. Backups and restore (Neon)

Neon keeps point-in-time history and branches.

1. In the Neon console, create a branch from `main` at the current time. That
   is an instant backup copy.
2. To test restore: create a branch from a past timestamp, copy its connection
   string, set it as `DATABASE_URL` in a temporary Render service or local
   shell, and run `python manage.py check` and `python manage.py migrate --plan`.
3. Delete the test branch when done.

## 6. Security checklist

- `DJANGO_DEBUG=False` and production settings module in use.
- HTTPS only (`SECURE_SSL_REDIRECT` is on; Render terminates TLS and forwards
  `X-Forwarded-Proto`).
- Secure cookies and HSTS enabled in production settings.
- Public and auth endpoints are rate limited.
- Audit log API (`/api/v1/audit/events/`) is Administrator/Co-Administrator
  only.
- No secret is committed; `backend/.env` stays local.
