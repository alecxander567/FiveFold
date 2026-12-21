# Team Client & Project Management Platform — Backend

> Product name: **TBD**  
> Scope: Backend/API only  
> Stack: Python, Django, Django REST Framework, MySQL (local development)

## 1. Overview

This project is an internal operations platform for a five-person software development team. It centralizes the team's client inquiries, project delivery, tasks, finances, member administration, notifications, and public portfolio content.

The backend exposes versioned REST APIs for a separate frontend application. It is designed as a **modular monolith**: one Django deployment with domain-focused apps and clear service boundaries.

## 2. Product goals

1. Keep client information and project history in one place.
2. Turn a client's initial needs into a structured project request.
3. Make project scope, duration, assignments, and progress visible to authorized members.
4. Track project budgets, expenses, service costs, payments, and member allocations accurately.
5. Notify the right people when action is required.
6. Maintain an approved public portfolio of projects and team members.
7. Provide an auditable record of important administrative and financial changes.

## 3. Main modules

| Module | Responsibility |
|---|---|
| Accounts & Members | Authentication, profiles, invitations, join requests, roles (Administrator, Co-Administrator, Member), approval, deactivation |
| Clients | Client organization/person records, contacts, inquiry history, private notes |
| Client Requests | Configurable request forms, secure public links, submissions, review |
| Projects | Project details, scope, timeline, status, client relationship |
| Tasks | Assignment, due dates, priority, status, comments, attachments |
| Finance | Budgets, expenses, service costs, payments, member allocations |
| Notifications | In-app notification records, email delivery, preferences, retries |
| Portfolio | Approved project showcases and member showcases |
| Activity & Audit | Timeline events and audit trail for sensitive actions |

## 4. Essential workflows

### A. Member onboarding
1. A person either accepts an invitation or creates an account and submits a join request.
2. A join request may include a portfolio and resume; both are optional.
3. An Administrator or Co-Administrator reviews the request and approves or rejects it.
4. An Administrator or Co-Administrator assigns the role (Administrator, Co-Administrator, or Member) and activates the account.
5. The member receives an email/in-app notification.

Roles are **Administrator**, **Co-Administrator**, and **Member**. Co-Administrators have full parity with Administrators. Members can read team records but cannot use admin features; they may edit their own profile and update tasks assigned to them. "Project lead" remains a project-level designation, not a global role.

### B. Client request intake
1. An Administrator or Co-Administrator creates or selects a request-form template.
2. They generate a unique, expiring public link and send it to the client.
3. The client answers required choices and may optionally add notes, files, or details.
4. The client submits without needing an internal account. Clients never get accounts in v1.
5. The backend stores the submission, marks it as new, and creates an inquiry/client record only according to the configured workflow.
6. All active team members receive an in-app notification and an email announcement.
7. An Administrator or Co-Administrator reviews the request, asks follow-up questions if needed, and converts it into a project or declines it.

The form is **optional for the team's workflow**: an Administrator or Co-Administrator may enter client and project details manually. When used, the submission is a record of the client's stated needs and a copy the client can rely on, not a client-facing account or portal.

### C. Project delivery
1. An approved request is converted into a project, or an Administrator/Co-Administrator creates a project manually.
2. They set scope, dates, budget, status, and a project lead designation.
3. Tasks are created and assigned to members.
4. Assignees receive notifications and can update the tasks assigned to them.
5. Project members collaborate through comments and activity updates.
6. The project is completed, archived, and optionally submitted for public showcasing.

### D. Finance tracking
1. An Administrator or Co-Administrator records the agreed project budget and payment schedule.
2. Service costs (hosting, domain, database, email, subscriptions, etc.) are recorded as expenses or recurring cost items.
3. Payments received and outstanding balances are tracked separately from the project budget.
4. Member shares are recorded as explicit allocations with a basis (fixed amount or agreed percentage).
5. Financial changes are audited. Members cannot access finance administration.

### E. Portfolio publishing
1. A completed project or member profile is submitted for showcase review.
2. An Administrator or Co-Administrator reviews the content and confirms public-safe fields.
3. Approved content is published through read-only public API endpoints.
4. Rejected or unpublished content remains private.

## 5. Suggested backend stack

- Python (use a currently supported stable release).
- Django.
- Django REST Framework.
- MySQL for local development. Production database engine is configured through the environment and should match development where practical.
- `PyMySQL` MySQL driver (pure Python; installs cleanly on Windows).
- Environment configuration using `django-environ` or an equivalent.
- Django's built-in password hashing and authentication.
- Token/session strategy selected for the frontend; evaluate secure cookie sessions versus JWT rather than adopting JWT automatically.
- Email through Django's email framework and an SMTP/provider adapter.
- Optional Redis + Celery for background email delivery and scheduled reminders.
- Object storage for uploaded files in production; local media storage for development only.
- OpenAPI documentation using `drf-spectacular`.
- Testing with Django's test framework or pytest + pytest-django.

Pin dependencies and document the exact supported versions in the dependency lock/requirements files.

## 6. Repository layout

```text
.
├── backend/
│   ├── config/
│   │   ├── settings/
│   │   │   ├── base.py
│   │   │   ├── development.py
│   │   │   ├── test.py
│   │   │   └── production.py
│   │   ├── urls.py
│   │   ├── asgi.py
│   │   └── wsgi.py
│   ├── apps/
│   │   └── accounts/          # more domain apps are added per phase
│   ├── common/                # shared, non-domain code (health, permissions, ...)
│   ├── tests/
│   ├── manage.py
│   ├── pyproject.toml         # ruff + pytest configuration
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   └── .env.example
├── docs/
│   └── OPEN_QUESTIONS.md
├── .github/workflows/ci.yml
├── AGENTS.md
├── ARCHITECTURE.md
├── DATABASE.md
├── DEVELOPMENT_PHASE.md
└── README.md
```

Each app should be split into `models/`, `api/`, `services/`, `selectors/`, and `tests/` as its complexity justifies. Keep interfaces/contracts separate from implementations.

## 7. Local setup

Prerequisites:
- Python version supported by the selected Django release (the project targets Python 3.13).
- MySQL server for local development.
- Git.

Create the local database and user once (adjust the password):

```sql
CREATE DATABASE team_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'team_db'@'localhost' IDENTIFIED BY 'your-password';
GRANT ALL PRIVILEGES ON team_db.* TO 'team_db'@'localhost';
-- Django creates a separate test database when running the test suite.
GRANT ALL PRIVILEGES ON test_team_db.* TO 'team_db'@'localhost';
FLUSH PRIVILEGES;
```

Then set up the backend (Windows PowerShell):

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
# Edit .env and set DB_PASSWORD (and a local DJANGO_SECRET_KEY).
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

On macOS/Linux use `source .venv/bin/activate` and `cp .env.example .env` instead.

Useful checks:

```powershell
python manage.py check
ruff check .
ruff format --check .
pytest
```

The test suite uses the configured database by default. For a quick local run without MySQL credentials, override the database for that shell only:

```powershell
$env:DB_ENGINE="django.db.backends.sqlite3"; $env:DB_NAME=":memory:"; pytest
```

## 8. Environment variables

Example names (never commit real values):

```env
DJANGO_SECRET_KEY=replace-me
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DJANGO_TIME_ZONE=Asia/Manila

# Local development uses MySQL. Database and user are both "team_db".
DB_ENGINE=django.db.backends.mysql
DB_NAME=team_db
DB_USER=team_db
DB_PASSWORD=replace-me
DB_HOST=127.0.0.1
DB_PORT=3306
DB_CONN_MAX_AGE=0

DEFAULT_CURRENCY=PHP
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
DEFAULT_FROM_EMAIL=no-reply@example.test

PUBLIC_FORM_BASE_URL=http://localhost:8000
```

Use a separate production configuration and secret store. `DEBUG` must be false in production.

## 9. API conventions

- Base path: `/api/v1/`
- JSON request and response bodies.
- UUID identifiers for core resources.
- Consistent pagination, filtering, validation errors, and permission handling.
- Use HTTP methods according to resource semantics.
- Document endpoints with OpenAPI.
- Public endpoints must be explicitly allowlisted and rate-limited.

Example endpoint groups:

```text
/api/v1/auth/
/api/v1/members/
/api/v1/clients/
/api/v1/client-request-templates/
/api/v1/client-request-links/
/api/v1/public/client-requests/
/api/v1/projects/
/api/v1/tasks/
/api/v1/finance/
/api/v1/notifications/
/api/v1/portfolio/
/api/v1/audit/
```

## 10. Security baseline

- Custom user model from the first migration.
- Role and object-level permission checks on the backend.
- Secure, random, expiring, revocable public form tokens; store token hashes where practical.
- Rate limits and spam controls on public form submission.
- Validate file type, size, and access before accepting uploads.
- Do not expose finance data or private client information in public APIs.
- Audit role changes, approvals, financial edits, project access changes, and publishing actions.
- Configure HTTPS, secure cookies, CSRF protection where applicable, CORS allowlists, and trusted hosts in production.
- Back up the database and test restoration.

## 11. Out of scope for the first release

- Full accounting or tax-compliance software.
- Payroll processing.
- Online payment gateway and automatic bank reconciliation.
- Client self-service portal beyond the secure request form and any explicitly approved follow-up flow.
- Real-time chat/video calls.
- Microservices.
- Native mobile applications.

These may be considered later after the core workflows are stable.

## 12. Documentation

- `AGENTS.md` — coding and AI-agent rules.
- `ARCHITECTURE.md` — system design and module boundaries.
- `DATABASE.md` — entities, relationships, and constraints.
- `DEVELOPMENT_PHASE.md` — implementation sequence and acceptance criteria.
- `docs/OPEN_QUESTIONS.md` — decisions still pending from the team.
