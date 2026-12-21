# Backend Development Phases

## Delivery approach

Build one complete backend workflow at a time. Keep the first release focused on the team's daily operational needs. Do not begin with dashboards or advanced automation before the underlying records, permissions, and workflows are reliable.

A phase is complete only when its acceptance criteria and tests pass.

## Phase 0 — Product decisions and repository foundation

### Scope
- Confirm product name, domain, and deployment target. (Product name and deployment target remain open.)
- Confirm initial roles and data visibility policy: **Administrator**, **Co-Administrator**, **Member**; Co-Administrators have full parity with Administrators; Members read team records and may edit their own profile and assigned tasks.
- Confirm currency and member-share policy. (Currency defaults to PHP; the share formula remains open.)
- Decide whether client records are created before or after request submission: either is allowed; the request form is optional and Administrators/Co-Administrators may enter client and project details manually.
- Decide whether clients need accounts in v1: **no**; clients receive optional secure request links only.
- Member onboarding policy: join requests require an account; portfolio and resume are optional; Administrator or Co-Administrator approval is required. Invitations are also supported.
- Create repository, virtual environment, dependency management, Django project, and local MySQL database.
- Configure environment-specific settings and `.env.example`.
- Add formatting/linting and test configuration.
- Add OpenAPI schema generation.

### Acceptance criteria
- Project starts locally using documented commands.
- MySQL connection works (local development).
- No secret is committed.
- Health endpoint works.
- Custom user model is configured before the first migration.
- OpenAPI schema is generated.
- CI runs checks and tests.
- Documentation reflects the confirmed role, client-account, member-request, and database decisions.

## Phase 1 — Accounts, authentication, roles, and member approval

### Scope
- Custom user model and member profile.
- Login/logout/current-user endpoints.
- Invitation creation, acceptance, expiry, and revocation.
- Member join requests: account required, optional portfolio and resume, Administrator/Co-Administrator approval.
- Pending/approved/rejected/suspended account states.
- Roles: Administrator, Co-Administrator, Member. Co-Administrators have full parity with Administrators.
- Member permissions: read team records; edit own profile; update assigned tasks.
- Member profile editing and activation/deactivation.
- Audit events for invitation, join-request, and approval actions.

### Acceptance criteria
- Administrator or Co-Administrator can invite a member.
- Invitee can accept a valid invitation and create/set credentials.
- Expired/revoked invitation cannot be used.
- A person with an account can submit a join request with an optional portfolio and resume.
- Administrator or Co-Administrator can approve or reject a join request.
- Pending/rejected members cannot access protected team endpoints.
- Only Administrator or Co-Administrator can approve members or change roles.
- Members can read team data but cannot perform admin actions; they can edit their own profile and update tasks assigned to them.
- Tests cover privilege escalation and unauthorized access.

## Phase 2 — Client management

### Scope
- Client and contact CRUD.
- Client status and source.
- Private internal notes.
- Search, filters, sorting, and pagination.
- Duplicate-client warning/validation policy.
- Client activity history foundation.

### Acceptance criteria
- Members can read client records; only Administrator or Co-Administrator can create or modify them.
- Internal notes are never returned from public endpoints.
- Client contacts can be managed independently.
- Search and pagination work without N+1 query regressions.

## Phase 3 — Client request form and inquiry intake (high priority)

### Scope
- Form templates and immutable versions.
- Question types: short text, long text, single choice, multiple choice, yes/no.
- Required/optional questions.
- Secure public link generation, expiry, revocation, and optional submission limits.
- Public form retrieval endpoint.
- Public submission endpoint with server-side schema validation.
- Submission review statuses.
- Team-wide in-app and email alert to all active members.
- Admin review, clarification, accept, and decline actions.
- Convert accepted submission to a client/project without duplicating records.
- Optional form workflow: Administrator or Co-Administrator may enter client and project details manually instead.
- No client accounts or client portal.

### Acceptance criteria
- Administrator or Co-Administrator can generate a unique link for a prospect/client.
- Client can open and submit the form without an account.
- The form is optional: Administrators/Co-Administrators can create client and project records without a submission.
- No client account is created by a submission.
- Optional notes can be left blank.
- Required answers and choice values are validated server-side.
- Expired/revoked/over-limit links are rejected.
- Duplicate submissions are controlled according to link policy.
- One submission creates one inquiry record and notification event.
- All active team members receive in-app notification and email delivery records.
- Email retries do not create duplicate delivery records.
- Public response exposes no internal IDs or private client notes unnecessarily.
- Tests cover invalid tokens, expired links, spam/rate limits, malformed answers, and notification fan-out.

## Phase 4 — Project management

### Scope
- Project CRUD and project status transitions.
- Project lead and project membership.
- Scope, start/target dates, priority, and project metadata.
- Milestones.
- Project activity timeline.
- Project archive/restore policy.
- Convert accepted client request to project.

### Acceptance criteria
- Administrator/Co-Administrator can create and manage projects; a designated project lead can manage only projects they lead.
- Members can see projects only when permitted.
- Invalid date ranges and invalid status transitions are rejected.
- A client request cannot be converted twice.
- Project membership changes are audited and notified.

## Phase 5 — Task management and notifications

### Scope
- Task CRUD.
- Assignment and reassignment.
- Status, priority, start date, due date, and completion timestamp.
- Task comments.
- In-app notifications.
- Email notifications for new assignments and reassignment.
- Notification read/unread endpoints and preferences.
- Optional background worker for delivery and due-date reminders.

### Acceptance criteria
- Admin/lead can create tasks for authorized projects.
- New assignee receives an in-app notification and email delivery.
- Reassignment notifies the new assignee and records the change.
- Members can update only allowed fields on tasks they are assigned to or authorized to manage.
- Invalid status transitions and date ranges are rejected.
- Notification retries are idempotent.
- Due-date reminders do not send repeatedly without a defined policy.

## Phase 6 — Finance management

### Scope
- Project budget and budget approval.
- Expense categories and project expenses.
- Hosting/domain/database/email/software service cost tracking.
- Client payment records and outstanding balance calculation.
- Member allocation proposals and approvals.
- Finance-only permissions: restricted to Administrator and Co-Administrator.
- Immutable audit events for financial changes.
- Budget revision/adjustment workflow if required.

### Acceptance criteria
- Monetary values use decimal precision and explicit currency.
- Finance endpoints are inaccessible to unauthorized members.
- Expenses, payments, and allocations are distinct records.
- Totals and balances are calculated consistently and tested.
- Member allocations cannot exceed the agreed distributable pool unless an authorized exception is recorded.
- Financial edits are traceable.
- No automatic share formula is implemented until the team approves the policy.

## Phase 7 — Project and member showcasing

### Scope
- Project showcase draft and submission.
- Member showcase/profile submission.
- Admin review, approval, rejection, publish, and unpublish.
- Public read-only endpoints for published content only.
- Technology tags and approved media metadata.
- Client consent tracking for client-identifying materials.

### Acceptance criteria
- Unapproved content is never returned by public endpoints.
- Public serializers expose only allowlisted fields.
- Admin review actions are audited.
- A project can be kept private even if completed.
- Publishing client-identifying materials requires recorded consent/authorization.

## Phase 8 — Hardening, integration, and release

### Scope
- Complete permission and security review.
- Rate limiting and public form abuse protection.
- Email provider integration and retry monitoring.
- Background worker and scheduled jobs if needed.
- File storage integration if uploads are included.
- Database indexes and query optimization.
- Structured logging and request IDs.
- Production settings, HTTPS, CORS/CSRF, backups, and restore test.
- API documentation and deployment guide.
- End-to-end tests across major workflows.

### Acceptance criteria
- CI checks, migrations check, and full test suite pass.
- Production secrets are managed outside source control.
- `DEBUG=False` and allowed hosts are configured.
- Backup and restore process is tested.
- Public/private endpoint review is complete.
- Team can demonstrate the full flow: invite or approve member → create client request link (or enter client manually) → client submits → team is notified → admin converts request → project/tasks assigned → expenses/payments/allocations tracked → showcase approved and published.

## Suggested implementation order

1. Foundation and custom user model.
2. Authentication, roles, and member approval.
3. Client records.
4. Client request form and team-wide alert.
5. Projects and project membership.
6. Tasks and assignment notifications.
7. Finance.
8. Portfolio showcasing.
9. Security hardening and deployment.

The client request form is a core differentiator and should be implemented early, after authentication and client foundations.

## Testing strategy

For each phase:
- Model tests: constraints, defaults, relationships, and validation.
- Service tests: business workflows and transactional behavior.
- API tests: request validation, response shape, status codes, and permissions.
- Security tests: cross-member/project access, public token abuse, and data leakage.
- Integration tests: email outbox creation, worker retries, and end-to-end request conversion.

## Team workflow recommendation

For a five-person team, assign ownership by domain while keeping one shared architecture and review process. Avoid five people independently designing overlapping models.

Suggested responsibilities (adapt to actual strengths):
- Backend lead: architecture, accounts/permissions, integration review.
- Developer 2: clients and request intake.
- Developer 3: projects and tasks.
- Developer 4: finance.
- Developer 5: notifications and portfolio, plus test/documentation support.

All contributors should understand the shared user model, permission rules, API conventions, and database relationships. Require pull requests and review migrations before merging.
