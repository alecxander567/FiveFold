# Backend Architecture

## 1. Architectural direction

Use a **Django modular monolith** backed by MySQL in local development (the production database engine is configured through the environment) and exposed through Django REST Framework.

A modular monolith is the practical choice for a five-person team: one deployable backend, one primary database, simpler local development and deployment, and clear domain boundaries without the operational overhead of microservices.

The frontend is outside this repository's scope. The backend owns validation, authorization, workflows, business rules, persistence, and integrations.

## 2. High-level architecture

```mermaid
flowchart TD
    Client[Web or Mobile Client] --> API[DRF API Layer]
    Public[Client Request Form] --> PublicAPI[Public DRF Endpoints]
    API --> Auth[Authentication and Permissions]
    PublicAPI --> PublicGuard[Token, Expiry, Rate Limit]
    Auth --> Services[Domain Services]
    PublicGuard --> Services
    Services --> Selectors[Query Selectors]
    Services --> ORM[Django ORM]
    Selectors --> ORM
    ORM --> DB[(Database)]
    Services --> Outbox[Notification Outbox]
    Outbox --> Worker[Background Worker - optional]
    Worker --> Email[Email Provider]
    Services --> Audit[Audit Events]
    Audit --> DB
    API --> Storage[Private Object Storage]
```

### Request lifecycle
1. Request reaches a versioned API endpoint.
2. Authentication runs for private endpoints.
3. Permission classes and queryset scoping enforce role and object access.
4. Serializer validates and normalizes request data.
5. A service executes the use case, using a transaction when multiple records must change together.
6. Selectors and the ORM retrieve or persist data.
7. An audit event and notification/outbox event are recorded where required.
8. The API returns a stable response representation.

## 3. Domain modules and responsibilities

### Accounts
Owns the custom user model, member profile, invitations, account status, role assignments, and member preferences.

Responsibilities:
- Admin/member role enforcement.
- Invitation acceptance and expiry.
- Approval, suspension, and deactivation.
- Profile visibility settings.
- Member availability and skills.

Avoid using Django's `is_staff` or `is_superuser` as the only business-role model. They serve Django administration/security purposes, not the complete application authorization model.

### Clients
Owns client organizations or individuals, contact methods, private notes, and inquiry relationships.

Responsibilities:
- Client profile and contact management.
- Duplicate detection guidance (email/domain/phone).
- Client status and relationship history.
- Restricted internal notes.

### Client Requests
Owns request-form templates, versions, public links, and submissions.

Responsibilities:
- An Administrator or Co-Administrator creates a form template from supported question types.
- An Administrator or Co-Administrator creates a secure link for a particular client or prospect.
- Link has expiry, revocation, optional submission limit, and status.
- Public form returns only the form schema and safe display data.
- Submission validates answers against the form version.
- Successful submission creates an inquiry and notification events.
- Admin can review, request clarification, accept, or decline.

**Form question types for the initial release:**
- Short text.
- Long text / optional notes.
- Single choice.
- Multiple choice.
- Yes/no.
- Date (only where relevant).
- File attachment (optional; add after upload security is implemented).

Each question should have a stable key, label, help text, required flag, order, and options where applicable. Store the exact form version with each submission so historical answers remain interpretable if the template changes.

Do not let public clients submit arbitrary model fields. Validate answers against the published form definition.

### Projects
Owns project records, project membership, scope, dates, status, milestones, and delivery metadata.

Suggested project statuses:
- Draft
- Planning
- In Progress
- On Hold
- Review
- Completed
- Cancelled
- Archived

Use explicit transition rules in a project service. For example, only authorized roles may mark a project completed or cancelled.

### Tasks
Owns tasks, assignees, due dates, priorities, statuses, comments, and attachments.

Suggested task statuses:
- Backlog
- To Do
- In Progress
- Blocked
- In Review
- Done
- Cancelled

A task may have one primary assignee in the first release. If multiple assignees are needed, add a task-assignment join table rather than storing comma-separated member IDs.

When an assignment changes, notify the new assignee. When a due date approaches or a task becomes overdue, create reminders according to notification preferences and schedule policy.

### Finance
Owns project budgets, expense records, service cost categories, client payments, and member allocations.

Keep these concepts separate:
- **Project budget:** agreed/approved budget for delivering the project.
- **Expense:** money spent by the team for the project.
- **Service cost:** a categorized expense or recurring operational cost (hosting, domain, database, email, software subscription, etc.).
- **Payment:** money received from the client, with date, amount, method/reference, and status.
- **Member allocation/share:** agreed distribution of a project amount among members. This is not automatically a payroll record.

Recommended first-release rules:
- Finance records are visible only to admins and explicitly authorized finance roles.
- Use `DecimalField` and an explicit currency code.
- Prevent negative amounts unless a specific adjustment/refund type permits them.
- Track payment status and outstanding balance without treating an unpaid invoice as received cash.
- Keep member allocation basis and calculation snapshot (fixed amount or percentage).
- Validate that allocations do not exceed the distributable amount, unless an admin explicitly records an approved exception.
- Do not calculate a member's share from the entire project budget by default; define whether it is based on net amount after approved expenses, a fixed pool, or another team-agreed rule.
- Historical financial records should be corrected with adjustments, not silently overwritten.

### Notifications
Owns in-app notifications, email delivery records, preferences, and retry state.

Events to support:
- Member invitation and approval/rejection.
- Task assignment or reassignment.
- Task due-date reminder and overdue notice.
- Project membership change.
- Client request submitted (all active team members, as required).
- Client request reviewed or converted.
- Project status change.
- Finance events only for authorized recipients.
- Showcase approval/rejection.

Use a notification service and a persistent outbox/delivery record. A committed business action must not be undone because an email provider is temporarily unavailable.

For production, use Celery + Redis or another supported background-job mechanism for retries and scheduled reminders. The first development iteration may use synchronous console email.

### Portfolio
Owns public-safe project showcases and member showcases.

Project showcase fields may include title, summary, technology tags, cover image, public links, and approved screenshots. Exclude client-confidential scope, financial information, private notes, and credentials.

Member showcase fields may include display name, role/title, approved bio, skills, profile image, and selected public projects. Members should control whether optional profile information is public, subject to admin approval.

Public API must return only records with an explicit published status.

### Activity and Audit
Activity is a user-facing timeline of relevant project/client/task events. Audit logs are a security and accountability record of sensitive changes.

Do not treat them as identical:
- Activity timeline: readable project updates and collaboration events.
- Audit log: actor, action, target, timestamp, request metadata where appropriate, and safe before/after values.

Audit events should be append-only through normal application workflows. Restrict access to audit data.

## 4. Roles and authorization

Confirmed global roles (stored on the user account):
- **Administrator:** full team-level access, member approvals, configuration, client/project management, finance, and publishing.
- **Co-Administrator:** full parity with an Administrator, including member approval, role changes, finance, and publishing.
- **Member:** can read team records but has no admin features. A member may edit their own profile and update tasks assigned to them.

Not global roles:
- **Project lead** is a per-project designation. It grants project-level management only where explicitly assigned.
- **Public client** has no account. A client only receives an optional secure request form link.
- A separate Finance Manager role is not used in v1; finance is Administrator/Co-Administrator only.

Authorization must combine role checks with object-level rules:
- Administrator and Co-Administrator pass all global role checks; any difference between them would require an explicit product decision.
- A member may read team records but cannot create, approve, change roles, or modify admin-managed records.
- A project lead designation may allow project-level management without granting global admin rights.
- Finance data is restricted to Administrator and Co-Administrator.
- Public endpoints must never return private client/project/member information.

Member access policy:
- Join requests require an existing account. Portfolio and resume attachments are optional.
- An Administrator or Co-Administrator approves or rejects join requests. Invitations follow the same approval rule.

## 5. API design

Base URL prefix: `/api/v1/`.

Use resource-oriented endpoints. Example groups:

```text
auth/
  login/
  logout/
  refresh/                 # only if JWT is selected
  me/

members/
  invitations/
  approvals/
  profiles/

clients/
  clients/
  clients/{id}/notes/

client-requests/
  templates/
  links/
  submissions/
  submissions/{id}/review/

public/
  request-forms/{token}/
  request-forms/{token}/submit/

projects/
  projects/
  projects/{id}/members/
  projects/{id}/milestones/

tasks/
  tasks/
  tasks/{id}/comments/
  tasks/{id}/attachments/

finance/
  budgets/
  expenses/
  payments/
  allocations/
  service-categories/

notifications/
  notifications/
  preferences/

portfolio/
  project-showcases/
  member-showcases/

audit/
  events/
```

Use `POST` for creation/actions, `GET` for reads, `PATCH` for partial updates, and `DELETE` only where deletion is safe. For important state changes, explicit action endpoints may be clearer than allowing arbitrary status updates.

## 6. Authentication strategy

Use Django's custom user model from the first migration.

Choose the frontend authentication method based on deployment topology:
- Prefer secure, HTTP-only cookie-based sessions for a same-site browser frontend when practical. Apply CSRF protection.
- Consider JWT for a separate mobile client or cross-domain architecture when there is a concrete need. Use short-lived access tokens, carefully handled refresh tokens, rotation/revocation, and secure storage.
- Do not store long-lived tokens in browser local storage by default.

Invitation and public-form tokens are separate from user authentication tokens.

## 7. Email and background jobs

Create domain events/outbox records inside the same database transaction as the business action. After commit, a worker sends email and marks delivery state.

Example:
- `TaskAssigned` -> in-app notification + email to new assignee.
- `ClientRequestSubmitted` -> in-app notification + email to all active team members.
- `MemberInvited` -> invitation email.
- `TaskDueSoon` -> scheduled reminder.

Use idempotency keys or unique event/delivery constraints so worker retries do not send duplicates. Store delivery status, attempt count, last error (redacted), and sent timestamp.

## 8. File uploads

For the first release, defer public client file uploads if they are not essential. When introduced:
- Enforce size limits and allowed MIME/content types.
- Generate server-side filenames.
- Store private files outside the public web root or in private object storage.
- Use authorized download endpoints or short-lived signed URLs.
- Scan uploads where a suitable scanning service is available.
- Never trust the filename extension or client-provided content type alone.

## 9. Operational concerns

- Separate development, test, and production settings.
- Use MySQL in development and the same engine in production where practical to avoid database behavior differences. The engine is selected by `DB_ENGINE` so a different production database can be configured deliberately.
- Use migrations as the schema source of truth.
- Add structured logs with request IDs and actor IDs, excluding sensitive payloads.
- Add health/readiness endpoints that do not expose secrets.
- Back up the database and test restore procedures.
- Monitor email delivery failures and background-job failures.
- Configure HTTPS, allowed hosts, CORS, CSRF, secure cookies, and trusted proxy settings correctly.
- Add database indexes based on actual query patterns and explain plans.

## 10. Decisions

Resolved:
- Roles are **Administrator**, **Co-Administrator**, and **Member**. Co-Administrators have full parity with Administrators. Members can read team records and may edit their own profile and assigned tasks.
- Clients do **not** receive accounts in v1; they only receive optional secure request links. The form is optional, and Administrators/Co-Administrators can enter client and project details manually.
- Member join requests require an existing account and are approved by an Administrator or Co-Administrator. Portfolio and resume attachments are optional. Members can also be invited.
- Local development uses MySQL.

Still to confirm:
1. Final product name and domain.
2. Production deployment target, hosting, and whether production uses MySQL or another database.
3. The exact member-share calculation rule and whether shares represent profit distribution, contractor fees, or an internal estimate.
4. Whether payments/invoices need formal numbering, tax fields, and downloadable documents.
5. Which email provider will be used.
6. Whether the team needs task comments, file attachments, milestones, and recurring service costs in v1.
7. Whether project showcase approval is admin-only or requires client consent as well.
