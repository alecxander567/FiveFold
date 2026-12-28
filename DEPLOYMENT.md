# Deployment Guide — Render (Backend, Free Tier) + Netlify (Frontend)

This guide deploys the Django backend to **Render** (free web service) with a
**Neon PostgreSQL** database, and the React frontend to **Netlify** (free).
The frontend uses a Netlify proxy so the browser stays on one origin. That
means session cookies and CSRF keep working without extra setup.

Do not commit secrets. Set every value in the provider dashboards.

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
4. Add these **Environment Variables**:

   | Variable | Value |
   |---|---|
   | `DJANGO_SETTINGS_MODULE` | `config.settings.production` |
   | `DJANGO_SECRET_KEY` | a long random string (new, not your local one) |
   | `DJANGO_DEBUG` | `False` |
   | `DJANGO_ALLOWED_HOSTS` | `YOUR-BACKEND.onrender.com` |
   | `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://YOUR-SITE.netlify.app` |
   | `DATABASE_URL` | your Neon connection string (with `?sslmode=require`) |
   | `DB_CONN_MAX_AGE` | `0` (Neon closes idle connections; keep this at 0) |
   | `DEFAULT_CURRENCY` | `PHP` |
   | `DJANGO_TIME_ZONE` | `Asia/Manila` |
   | `PUBLIC_FORM_BASE_URL` | `https://YOUR-BACKEND.onrender.com` |
   | `FRONTEND_FORM_BASE_URL` | `https://YOUR-SITE.netlify.app` |
   | `BREVO_API_KEY` | your Brevo API key |
   | `BREVO_SENDER_EMAIL` | your verified Brevo sender |
   | `EMAIL_FROM_NAME` | `FiveFold` |
   | `PROJECT_REQUIREMENTS_EMAIL` | the inbox that receives new requests |
   | `DJANGO_LOG_LEVEL` | `INFO` |

   `RENDER_EXTERNAL_HOSTNAME` is set by Render and added to `ALLOWED_HOSTS`
   automatically. Leave `CORS_ALLOWED_ORIGINS` empty when you use the Netlify
   proxy. Set it to `https://YOUR-SITE.netlify.app` only if the browser calls
   the Render URL directly.

5. Deploy. The build command applies migrations to Neon.
6. Open `https://YOUR-BACKEND.onrender.com/health/` and `/health/ready/`.
   Both must return `ok`.
7. Create the first administrator (Render Shell or locally with the production
   env values):
   ```bash
   python manage.py createsuperuser
   ```
   Then promote the account to the Administrator role (or create it with
   `role="admin"` via the admin site).

### Scheduled jobs on Render

Render free services sleep after about 15 minutes without traffic, and the
included Cron Jobs need a paid plan. To retry emails and send task reminders,
use one of these:

- A second free Render web service with the same env and a start command that
  runs a loop is **not** recommended.
- Run the commands manually from the Render Shell when needed:
  ```bash
  python manage.py retry_email_deliveries
  python manage.py send_due_date_reminders
  ```
- Or run them from a free scheduler (GitHub Actions `schedule` workflow or
  cron-job.org) that sends an authenticated request or runs a task.

Email delivery is stored in an outbox and retried safely, so a missed schedule
never loses an email.

### Cold starts (free tier)

The Render free web service sleeps after inactivity. The first request may take
30–60 seconds. The frontend shows a loading/wake page and polls `/health/`
until the server answers, then continues automatically.

## 3. Frontend on Netlify

1. Edit `frontend/netlify.toml` and replace `YOUR-BACKEND.onrender.com` with
   your Render hostname in both redirect blocks. Commit the change.
2. In Netlify choose **Add new site → Import an existing project** and connect
   this repository.
3. Settings:
   - **Base directory:** `frontend`
   - **Build command:** `npm run build`
   - **Publish directory:** `dist`
4. Do **not** set `VITE_API_BASE_URL`. The app calls `/api/v1` and `/health/`
   on the Netlify origin, and `netlify.toml` proxies them to Render.
5. Deploy. Open `https://YOUR-SITE.netlify.app`.

If you use a Netlify subdomain other than the one you put in
`DJANGO_CSRF_TRUSTED_ORIGINS`, update that variable on Render and redeploy.

### Optional: direct API calls instead of the Netlify proxy

If you prefer the browser to call Render directly:

1. Set `VITE_API_BASE_URL=https://YOUR-BACKEND.onrender.com/api/v1` in Netlify.
2. On Render set `CORS_ALLOWED_ORIGINS=https://YOUR-SITE.netlify.app`,
   `DJANGO_SESSION_COOKIE_SAMESITE=None`, and `DJANGO_CSRF_COOKIE_SAMESITE=None`.
3. Keep `DJANGO_CSRF_TRUSTED_ORIGINS=https://YOUR-SITE.netlify.app`.

The proxy setup above is simpler and avoids cross-site cookie rules.

## 4. Verify after deploy

1. Open the Netlify site. The FiveFold loading page shows, then the home page.
2. Sign in through the workspace (`?workspace=1`). Check the browser keeps the
   session after a page reload.
3. Submit the public request form; the team gets notifications and email.
4. Confirm `/health/ready/` reports `database: ok` (Neon connection works).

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
