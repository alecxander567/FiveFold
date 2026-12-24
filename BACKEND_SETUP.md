# Backend Local Setup — Instructions for an AI Coding Agent

Read this file top to bottom and follow the steps in order. Do not skip steps.
Do not invent other commands. If a step fails, fix the cause shown in the error
and run the same step again.

## 1. Purpose

This repository contains the **backend only** (Django + Django REST Framework +
MySQL). The React frontend runs as a separate process on the same computer.
Goal of this setup: the frontend developer can run the backend and the frontend
locally on a Windows PC and use the system end to end.

Product name is not final. Do not hardcode a product name anywhere.

## 2. Facts about this repository

- Backend root folder: `backend/`
- Frontend root folder: `frontend/`
- Python target: **3.13**
- Virtual environment location used by this project: `backend/.venv`
- Settings module for local work: `config.settings.development` (already the
  default in `manage.py`)
- API base path: `/api/v1/`
- Backend dev URL: `http://127.0.0.1:8000`
- Frontend dev URL: `http://127.0.0.1:5173`
- The Vite dev server proxies `/api` to `http://127.0.0.1:8000`
  (see `frontend/vite.config.ts`). Session cookies stay same-origin, so **no
  CORS package is needed and none is installed**. Do not add CORS settings.
- Database: MySQL, database name `team_db`, database user `team_db`.
- Auth is Django **session authentication**. Do not add JWT.

## 3. Required secrets — read this before you run anything

The project owner sends the real environment variable values in a private
message (PM). This file never contains them, and they must never be committed.

Rules:

1. Ask the owner for the `.env` values if you do not have them yet.
2. Put the values only in `backend/.env`.
3. `backend/.env` is gitignored. Keep it that way.
4. Never write real keys, passwords or tokens into `README.md`,
   `.env.example`, source code, tests, commits or chat logs.
5. `.env.example` must stay with safe placeholder values only.

The values the owner sends map to these variables in `backend/.env`:

- `DJANGO_SECRET_KEY`
- `DB_PASSWORD` (and confirm `DB_NAME`, `DB_USER`, `DB_HOST`, `DB_PORT`)
- `BREVO_API_KEY`, `BREVO_SENDER_EMAIL`, `EMAIL_FROM_NAME` (email sending)
- `PROJECT_REQUIREMENTS_EMAIL` (inbox for submitted project requirements)

## 4. Prerequisites to check on the PC

Run these checks first and stop if one fails:

```bash
python --version        # must be 3.13.x
git --version
node --version          # only needed for the frontend
```

MySQL must be installed and running. Check it:

```bash
mysql --version
```

If MySQL is not installed, install **MySQL Community Server 8.x** with the
default port `3306`, then start the MySQL service before you continue.

## 5. Create the local database and database user (do this once)

Open a MySQL shell as root (`mysql -u root -p`) and run these statements.
Replace `PASTE_DB_PASSWORD_HERE` with the `DB_PASSWORD` the owner sent you.

```sql
CREATE DATABASE IF NOT EXISTS team_db
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'team_db'@'localhost' IDENTIFIED BY 'PASTE_DB_PASSWORD_HERE';
GRANT ALL PRIVILEGES ON team_db.* TO 'team_db'@'localhost';
-- Django creates a separate test database when the test suite runs.
GRANT ALL PRIVILEGES ON test_team_db.* TO 'team_db'@'localhost';
FLUSH PRIVILEGES;
```

Notes:

- The user must be able to create the `test_team_db` database, or the test
  suite will fail with an access error.
- Do not change the database name or user name. The `.env` values expect
  `team_db`.

## 6. Install the backend

Windows PowerShell, from the repository root:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

If PowerShell blocks the activate script, run this once in the same window:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Git Bash alternative:

```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

`requirements-dev.txt` already includes `requirements.txt` (Django 5.2,
DRF, drf-spectacular, PyMySQL, django-environ) plus pytest and ruff.

## 7. Create `backend/.env`

Create the file from the template, then replace the placeholders with the values
the owner sent you.

PowerShell:

```powershell
Copy-Item .env.example .env
```

Git Bash:

```bash
cp .env.example .env
```

Values that must be correct for a local run:

| Variable | Local value |
|---|---|
| `DJANGO_DEBUG` | `True` |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` |
| `DB_ENGINE` | `django.db.backends.mysql` |
| `DB_NAME` | `team_db` |
| `DB_USER` | `team_db` |
| `DB_HOST` | `127.0.0.1` |
| `DB_PORT` | `3306` |
| `FRONTEND_FORM_BASE_URL` | `http://localhost:5173` |
| `PUBLIC_FORM_BASE_URL` | `http://localhost:8000` |

`DB_PASSWORD` and every email value come from the owner. If the owner does not
send Brevo values, leave `BREVO_API_KEY` commented out. Email then prints to the
backend terminal instead of being sent.

## 8. Run migrations

From `backend/` with the virtual environment active:

```bash
python manage.py migrate
```

The migrations also seed the default public request form template
(`Let's Talk`). You do not need a separate seed command.

Confirm that no model change is missing a migration:

```bash
python manage.py makemigrations --check --dry-run
```

Expected result: `No changes detected`. If it lists changes, stop and report it
to the owner. Do not create new migrations to hide the difference.

## 9. Create an admin account

```bash
python manage.py createsuperuser
```

Use a local email and password. This account is needed to:

- log in to the dashboard,
- review client requests,
- create projects (the admin becomes the default project lead).

Show these credentials to the frontend developer. Do not commit them.

## 10. Start the backend

```bash
python manage.py runserver 127.0.0.1:8000
```

Keep this terminal open. The server auto-reloads when code changes.

Check that it works:

- `http://127.0.0.1:8000/health/` returns a healthy response.
- `http://127.0.0.1:8000/health/ready/` checks the database connection.
- `http://127.0.0.1:8000/api/docs/` shows the API documentation.
- `http://127.0.0.1:8000/admin/` opens the Django admin.

## 11. Start the frontend against this backend

In a second terminal, from the repository root:

```bash
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. Keep the `/api` proxy in
`frontend/vite.config.ts` pointing to `http://127.0.0.1:8000`. Do not set
`VITE_API_BASE_URL` unless the backend moves to another host or port.

## 12. Email behaviour in local development

- With `BREVO_API_KEY` empty: emails print in the backend terminal. Password
  reset codes and request announcements appear there. This is enough to test
  password reset locally.
- With `BREVO_API_KEY` set: emails go through the Brevo HTTP API to real inboxes.
- Emails are stored in an outbox table first and sent after the business action
  commits. A failed email never rolls back a saved request or project.
- Retry unsent emails at any time:

```bash
python manage.py retry_email_deliveries
```

## 13. Checks to run after setup

Run all four and report the exact output:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
ruff check .
ruff format --check .
pytest
```

- `pytest` runs with `config.settings.test`, which needs the MySQL test
  database permission from step 5.
- Expected state of this repository: the full suite passes (203 tests at the
  time of writing) and `ruff` reports no findings.
- If MySQL is not available and you only want a quick check, run this in
  PowerShell for that window only:

```powershell
$env:DB_ENGINE="django.db.backends.sqlite3"; $env:DB_NAME=":memory:"; pytest
```

Do not put that override into `.env`.

## 14. Common problems

| Symptom | Cause and fix |
|---|---|
| `Access denied for user 'team_db'` | Wrong `DB_PASSWORD`, or step 5 was not run. Fix the value in `backend/.env`. |
| `Unknown database 'team_db'` | The database was not created. Run step 5. |
| `Can't connect to MySQL server` | MySQL service is not running. Start it. |
| Test suite fails creating `test_team_db` | Missing grant in step 5. Run the `GRANT` line again. |
| Login works but POST requests return `403 CSRF` | `DJANGO_CSRF_TRUSTED_ORIGINS` does not include the frontend origin. Fix `.env` and restart the server. |
| Frontend calls return `404` on `/api/...` | Backend is not running, or the Vite proxy target is wrong. |
| Emails do not arrive | `BREVO_API_KEY` is empty, so email prints in the terminal. Check the terminal or ask the owner. |
| `ModuleNotFoundError: No module named 'config'` | You are not in `backend/`, or the virtual environment is not active. |

## 15. Rules while working in this repository

- Read `AGENTS.md`, `README.md`, `ARCHITECTURE.md`, `DATABASE.md` and
  `DEVELOPMENT_PHASE.md` before you change backend code.
- Your task here is setup only. Do not refactor, rename or reformat unrelated
  code, and do not add packages that the project does not already use.
- Keep business logic in `services/` and data access in `selectors/`. Do not put
  business logic in serializers, views, signals or `model.save()`.
- Never commit `backend/.env`, real credentials or local database dumps.
- Do not change migrations that were already applied. If a model needs a
  change, create a new migration and tell the owner.
- Report back: the commands you ran, their results, any value you had to ask the
  owner for, and any step you could not finish.
