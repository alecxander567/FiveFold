# AGENTS.md

## Project Context
This repository contains the **backend only** for a team-operated client, project, and finance management platform. The team currently has five members. The backend is built with **Python, Django, Django REST Framework, and MySQL for local development** (the production database engine is configured through the environment).

The platform helps the team:
- Manage clients, inquiries, and project requests.
- Plan projects, assign tasks, and track delivery.
- Manage team members, roles, approvals, and availability.
- Track project budgets, expenses, service costs, and member shares.
- Notify members and clients through email.
- Publish approved project and member showcases.

The product name is not finalized. Do not hardcode a product name into application logic.

## Non-negotiable Engineering Rules

### Architecture and separation of concerns
- Use a **modular monolith**. Do not introduce microservices without an explicit architectural decision.
- Organize code by Django domain app, with clear boundaries between apps.
- Keep HTTP concerns in API views/viewsets and serializers.
- Keep business rules in `services/` modules.
- Keep database query composition and reusable data access in `selectors/` modules where useful.
- Keep Django models focused on persistence, relationships, constraints, and small model-level behavior.
- Keep external integrations (email, storage, payment providers if ever added) behind dedicated service or adapter modules.
- Do not put business logic in serializers, views, signals, or model `save()` overrides.
- Use signals only for genuinely decoupled framework events. Prefer explicit service calls for important workflows.
- Avoid circular imports and cross-app access to another app's private implementation. Expose stable service functions.

### Suggested app structure
Each domain app may follow this structure when it grows:

```text
apps/
  projects/
    models/
      __init__.py
      project.py
      task.py
    api/
      serializers/
      views/
      urls.py
      permissions.py
    services/
      project_service.py
      task_service.py
    selectors/
      project_selectors.py
    tests/
      test_models.py
      test_services.py
      test_api.py
```

Do not create empty folders or split every small class into a separate file prematurely. A smaller app may begin with `models.py`, `serializers.py`, `views.py`, and `services.py`, then be split when justified.

### Interfaces and naming
- If an `interfaces/` folder is introduced, it must contain **interfaces/contracts only** (for example, Python `Protocol` definitions or abstract base classes). Do not put implementations there.
- Keep business logic only in `services/`.
- Keep database query helpers only in `selectors/`.
- Use descriptive, domain-specific names. Avoid generic files such as `helpers.py`, `common.py`, or `utils.py` unless their responsibility is genuinely shared and narrowly defined.
- Prefer explicit types and clear function signatures. Add type hints to service functions and non-trivial helpers.

## Django and API conventions
- Use Django REST Framework for REST APIs.
- Use UUID primary keys for externally referenced core records unless there is a clear reason not to.
- Use Django's custom user model from the beginning. Do not switch user models after migrations and production data exist.
- Use `settings.AUTH_USER_MODEL` in relationships.
- Use serializers for input validation and response representation, not as the home of complex business workflows.
- Use explicit permissions for every non-public endpoint.
- Scope querysets to the authenticated user's role, team membership, or project membership. Never rely on frontend filtering for access control.
- Use transactions (`transaction.atomic`) for multi-record workflows such as accepting a request, creating a project, recording an expense, or allocating member shares.
- Use `select_related` and `prefetch_related` to prevent N+1 queries.
- Paginate list endpoints and provide filtering, ordering, and search where appropriate.
- Return consistent API errors and appropriate HTTP status codes.
- Keep API versioning under `/api/v1/`.

## Security and privacy
- Never commit secrets, credentials, API keys, email passwords, or production database URLs.
- Read configuration from environment variables. Keep `.env.example` limited to safe placeholders.
- Validate and normalize all user-supplied input on the backend.
- Use Django password hashing and authentication mechanisms; never store plaintext passwords.
- Apply least-privilege access. Admin-only operations must be enforced on the backend.
- Public client request forms must use unguessable tokens, have configurable expiry, and support revocation.
- Do not expose internal finance records, private client notes, member personal details, or unpublished showcases through public endpoints.
- Rate-limit public form endpoints and authentication-sensitive endpoints.
- Protect against IDOR by checking object-level access on every detail/update/delete operation.
- Record audit events for sensitive actions and financial changes.
- Do not log passwords, tokens, full form answers containing sensitive information, or secrets.

## Financial correctness
- Use `DecimalField` / Python `Decimal` for all monetary values. Never use floating-point values for money.
- Store an explicit currency code (default may be configured as PHP) for each financial record or financial context.
- Define whether budgets and costs are tax-inclusive or tax-exclusive where relevant.
- Keep budget, expense, payment, and member allocation concepts separate.
- Do not silently recalculate or overwrite historical financial records. Use adjustments or new records with an audit trail.
- Use database constraints and service-level validation to prevent invalid allocations and duplicate records.

## Email and background work
- Send email through a dedicated notification service, not directly from views.
- For the first release, Django's email backend may send synchronously in development. Use a background worker for production email delivery when configured.
- Email failures must not roll back an already committed business action. Persist notification/outbox records and retry delivery.
- Make notification jobs idempotent to avoid duplicate emails.
- Do not send an email to every user for every event by default. Respect notification preferences and event relevance, except for explicitly required team-wide new-client-request announcements.

## Testing and quality
- Add tests for every business rule and permission boundary.
- Prioritize tests for finance calculations, member allocations, public request tokens, project/task assignment, and notification fan-out.
- Test both allowed and denied access.
- Use factories or fixtures for repeatable test data.
- Run formatting, linting, migrations checks, and the test suite before considering a phase complete.
- Do not mark a feature complete based only on a successful manual happy-path test.
- Never make broad rewrites when a targeted change is sufficient.

## Workflow for AI coding agents
1. Read `README.md`, `ARCHITECTURE.md`, `DATABASE.md`, and `DEVELOPMENT_PHASE.md` before implementing.
2. Identify the active development phase and implement only its scope.
3. Inspect the existing code before changing it. Preserve established conventions.
4. Propose a short implementation plan for multi-file changes.
5. Implement one feature or coherent vertical slice at a time.
6. Add or update tests alongside the implementation.
7. Update documentation and API examples when behavior or schema changes.
8. Run relevant tests and report exact commands and outcomes.
9. List changed files, migrations created, assumptions, and known limitations.
10. Do not invent requirements. Record unresolved product decisions in `docs/OPEN_QUESTIONS.md` or ask the project owner.

## Definition of done
A backend feature is complete only when:
- Its data model and constraints are implemented.
- Its service-layer business rules are implemented.
- Its API endpoints and permissions are implemented where applicable.
- Tests cover success, validation failure, and unauthorized access.
- Migrations are included and checked.
- Relevant documentation is updated.
- No secrets or unrelated changes are included.
