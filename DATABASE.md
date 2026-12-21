# Database Design

## 1. Database conventions

- Database: MySQL for local development (the engine is configurable through `DB_ENGINE`; production may use MySQL or another supported engine deliberately).
- ORM: Django ORM.
- Primary keys: UUID for core business entities.
- Timestamps: `created_at`, `updated_at` where appropriate; use timezone-aware datetimes.
- Money: `DecimalField` plus a three-letter currency code (default configured as `PHP`).
- Statuses: use Django `TextChoices` or controlled lookup tables when administrators must manage values.
- Relationships: use explicit foreign keys and join models; do not store lists of IDs in text/JSON fields.
- Deletion: use `PROTECT` or `SET_NULL` for records with financial/audit/history value. Use `CASCADE` only when child data should genuinely cease to exist with its parent.
- Add database constraints for uniqueness and valid ranges wherever possible.

Create a custom user model before the first migration.

## 2. Entity relationship overview

```mermaid
erDiagram
    USER ||--o| MEMBER_PROFILE : has
    USER ||--o{ INVITATION : invited_by
    CLIENT ||--o{ CLIENT_CONTACT : has
    CLIENT ||--o{ CLIENT_NOTE : has
    CLIENT ||--o{ CLIENT_REQUEST_LINK : receives
    REQUEST_TEMPLATE ||--o{ REQUEST_TEMPLATE_VERSION : versions
    REQUEST_TEMPLATE_VERSION ||--o{ REQUEST_QUESTION : defines
    CLIENT_REQUEST_LINK ||--o{ REQUEST_SUBMISSION : receives
    REQUEST_SUBMISSION ||--o{ REQUEST_ANSWER : contains
    CLIENT ||--o{ PROJECT : owns
    PROJECT ||--o{ PROJECT_MEMBER : includes
    USER ||--o{ PROJECT_MEMBER : joins
    PROJECT ||--o{ TASK : contains
    USER ||--o{ TASK : assigned
    TASK ||--o{ TASK_COMMENT : has
    PROJECT ||--o{ PROJECT_MILESTONE : has
    PROJECT ||--o| PROJECT_BUDGET : budget
    PROJECT ||--o{ EXPENSE : incurs
    PROJECT ||--o{ PAYMENT : receives
    PROJECT ||--o{ MEMBER_ALLOCATION : distributes
    USER ||--o{ MEMBER_ALLOCATION : allocated
    USER ||--o{ NOTIFICATION : receives
    USER ||--o{ AUDIT_EVENT : performs
    PROJECT ||--o| PROJECT_SHOWCASE : may_publish
    USER ||--o| MEMBER_SHOWCASE : may_publish
```

## 3. Core tables

Field types below are conceptual. Use Django model field equivalents and adjust lengths after implementation.

### `accounts_user`
Use a custom `AbstractBaseUser` + `PermissionsMixin`-based model.

| Field | Type | Notes |
|---|---|---|
| id | UUID | Primary key |
| email | EmailField | Unique; login identifier (username is removed) |
| password | Django password field | Hashed by Django |
| first_name / last_name | String | Optional display name parts |
| role | Choice | admin, co_admin, member; default member |
| is_active | Boolean | Account enabled |
| is_staff | Boolean | Django admin access only |
| date_joined | DateTime | Creation/join timestamp |

Use a custom manager and configure `AUTH_USER_MODEL` before initial migrations. The role field is the business authorization model; Django's `is_staff`/`is_superuser` only govern Django admin.

### `accounts_memberprofile`
| Field | Type | Notes |
|---|---|---|
| id | UUID | Primary key |
| user_id | FK User | One-to-one |
| display_name | String | Public/internal display name |
| phone | String nullable | Private contact |
| job_title | String nullable | Team role/title |
| bio | Text nullable | Profile biography |
| approval_status | Choice | pending, approved, rejected |
| availability_status | Choice | available, busy, unavailable |
| joined_on | Date nullable | Team start date |
| created_at / updated_at | DateTime | Timestamps |

Skills can be a separate `Skill` + `MemberSkill` relationship if they need filtering and reuse.

### `accounts_user.role`
The v1 business roles are fixed choices on the user record: `admin` (Administrator), `co_admin` (Co-Administrator), and `member` (Member). Co-Administrators have full parity with Administrators.

Do not add separate `accounts_role`/`accounts_userrole` tables in v1. Django groups and permissions remain available for Django admin mechanics, but they are not the business role model. Project membership remains the object-level access mechanism.

### `accounts_invitation`
| Field | Type | Notes |
|---|---|---|
| id | UUID | Primary key |
| email | EmailField | Invitee |
| token_hash | String | Store hash, not raw token |
| invited_by_id | FK User | Admin |
| expires_at | DateTime | Expiry |
| accepted_at | DateTime nullable | Acceptance |
| revoked_at | DateTime nullable | Revocation |
| status | Choice | pending, accepted, expired, revoked |

Add uniqueness or active-invitation validation to prevent multiple simultaneous active invitations for the same email.

### `accounts_memberrequest`
A request to join the team from a person who already has an account.

| Field | Type | Notes |
|---|---|---|
| id | UUID | Primary key |
| user_id | FK User | Requester |
| message | Text nullable | Why they want to join |
| portfolio_url | URL nullable | Optional portfolio link |
| portfolio_file_key | String nullable | Optional uploaded portfolio |
| resume_file_key | String nullable | Optional uploaded resume |
| status | Choice | pending, approved, rejected, withdrawn |
| reviewed_by_id | FK User nullable | Administrator or Co-Administrator |
| reviewed_at | DateTime nullable | Decision timestamp |
| review_notes | Text nullable | Internal notes |
| created_at / updated_at | DateTime | Timestamps |

Portfolio and resume are optional; approval is still an explicit human decision. Allow at most one pending request per user with a conditional unique constraint. Invitations remain an alternative path to the same approval rule.

## 4. Client and intake tables

### `clients_client`
Fields: `id`, `client_type` (individual/business), `name`, `organization_name` nullable, `primary_email` nullable, `primary_phone` nullable, `website` nullable, `industry` nullable, `status`, `source`, `created_by_id`, timestamps.

Do not require every client to have an email if the team may receive referrals or walk-in inquiries. Validate available contact methods in the intake workflow.

### `clients_clientcontact`
Fields: `id`, `client_id`, `name`, `role` nullable, `email` nullable, `phone` nullable, `is_primary`, timestamps.

### `clients_clientnote`
Fields: `id`, `client_id`, `author_id`, `body`, `visibility` (internal), timestamps.

Keep internal notes out of all public serializers.

### `client_requests_requesttemplate`
Fields: `id`, `name`, `description`, `is_active`, `created_by_id`, timestamps.

### `client_requests_templateversion`
Fields: `id`, `template_id`, `version_number`, `schema_json` (validated form definition snapshot), `published_at`, `created_by_id`.

Unique constraint: `(template_id, version_number)`. Once a version is used by a submission, do not mutate it; publish a new version.

### `client_requests_question`
Optional normalized representation of questions if the team needs question-level querying/reporting. Fields: `id`, `template_version_id`, `key`, `label`, `help_text`, `question_type`, `is_required`, `position`, `options_json`, `validation_json`.

Unique constraint: `(template_version_id, key)` and `(template_version_id, position)`.

Choose either a versioned JSON schema or normalized question rows as the source of truth. Do not maintain two independently editable definitions. For this project, normalized question rows are easier to query; a JSON snapshot may be stored for immutable rendering if needed.

### `client_requests_formlink`
Fields: `id`, `client_id` nullable, `template_version_id`, `token_hash`, `created_by_id`, `expires_at`, `revoked_at`, `max_submissions`, `submission_count`, `status`, `created_at`.

Never store a raw public token. Generate a cryptographically secure token, show it once to the admin for sending, store only its hash, and compare hashes on lookup. Apply rate limits and expiry checks.

### `client_requests_submission`
Fields: `id`, `form_link_id`, `template_version_id`, `client_id` nullable, `submitted_name`, `submitted_email` nullable, `submitted_phone` nullable, `status` (new, reviewing, needs_clarification, accepted, declined, converted), `submitted_at`, `reviewed_by_id` nullable, `reviewed_at` nullable, `review_notes` nullable, `converted_project_id` nullable.

Store the submitter's contact snapshot even if linked to an existing client so the original submission remains historically accurate.

### `client_requests_answer`
Fields: `id`, `submission_id`, `question_id` nullable, `question_key`, `answer_json`, `created_at`.

Store the question key and a safe label/snapshot or reference to the immutable template version so old answers remain understandable. Validate answer types against the version's question definition.

## 5. Project and task tables

### `projects_project`
Fields:
- `id`
- `client_id` (FK)
- `name`
- `summary`
- `description` / scope
- `status`
- `priority`
- `start_date` nullable
- `target_end_date` nullable
- `actual_start_at` nullable
- `completed_at` nullable
- `project_lead_id` (FK User, nullable)
- `created_by_id`
- `source_submission_id` nullable, unique where non-null
- timestamps

Validation: target end date must not precede start date. A request submission should not be converted into multiple projects unless an explicit split-project workflow is added.

### `projects_projectmember`
Fields: `id`, `project_id`, `user_id`, `project_role`, `joined_at`, `left_at` nullable.

Unique constraint: `(project_id, user_id)` for the active membership model, or use a conditional unique constraint if historical membership rows are retained.

### `projects_milestone`
Fields: `id`, `project_id`, `title`, `description` nullable, `due_date` nullable, `status`, `position`, `created_by_id`, timestamps.

### `tasks_task`
Fields: `id`, `project_id`, `title`, `description`, `status`, `priority`, `assignee_id` nullable, `created_by_id`, `start_date` nullable, `due_date` nullable, `completed_at` nullable, `position`, timestamps.

Validation: due date must not precede start date. If tasks need multiple assignees, add `tasks_taskassignment(task_id, user_id, assigned_by_id, assigned_at)` with a unique `(task_id, user_id)` constraint.

### `tasks_taskcomment`
Fields: `id`, `task_id`, `author_id`, `body`, timestamps.

### `tasks_taskattachment`
Fields: `id`, `task_id`, `uploaded_by_id`, `storage_key`, `original_filename`, `content_type`, `size_bytes`, timestamps. Add only after secure upload/download handling is designed.

## 6. Finance tables

### `finance_projectbudget`
Fields: `id`, `project_id` (one-to-one), `approved_amount` Decimal, `currency` Char(3), `notes`, `approved_by_id`, `approved_at`, timestamps.

Consider budget revisions as separate version/adjustment records rather than overwriting approved history.

### `finance_expensecategory`
Fields: `id`, `name`, `code` unique, `is_active`, `is_recurring`.

Examples: hosting, domain, database, email, software_subscription, equipment, travel, other.

### `finance_expense`
Fields: `id`, `project_id` nullable, `category_id`, `description`, `amount` Decimal, `currency`, `incurred_on`, `vendor` nullable, `reference` nullable, `recorded_by_id`, `status` (draft, approved, rejected, voided), timestamps.

Use a separate recurring-cost schedule only if recurring costs are in the first release. A recurring schedule should generate individual expense records rather than overwrite one running total.

### `finance_payment`
Fields: `id`, `project_id`, `client_id`, `amount` Decimal, `currency`, `received_on` nullable, `method` nullable, `reference` nullable, `status` (pending, received, failed, refunded, voided), `recorded_by_id`, timestamps.

This is a manual tracking record in v1, not proof of bank settlement. Keep refunds/adjustments traceable.

### `finance_memberallocation`
Fields: `id`, `project_id`, `user_id`, `basis` (fixed, percentage), `basis_value` Decimal, `allocated_amount` Decimal, `currency`, `description`, `status` (proposed, approved, paid, cancelled), `approved_by_id` nullable, `approved_at` nullable, timestamps.

Store the calculated amount as a snapshot. Define the team's distributable pool and calculation policy before implementing automatic share calculations. Enforce percentage totals and amount limits in a transactional service; add database constraints for simple row-level bounds.

### Optional finance additions
- `finance_budgetrevision`: immutable record of approved budget changes.
- `finance_invoice`: only if formal invoices are needed; include invoice number, issue/due dates, line items, status, and tax policy.
- `finance_recurringcost`: schedule for ongoing hosting/domain/subscription expenses.
- `finance_adjustment`: explicit correction/refund/rounding entries.

Do not build a full accounting ledger in the first release unless required.

## 7. Notifications and audit tables

### `notifications_notification`
Fields: `id`, `recipient_id`, `event_type`, `title`, `body`, `target_type`, `target_id`, `read_at` nullable, `created_at`.

Use a generic target reference carefully. If referential integrity is important, use explicit nullable foreign keys or a supported generic relation with safeguards.

### `notifications_emaildelivery`
Fields: `id`, `event_key` unique/idempotency key, `recipient_email`, `template_key`, `context_json` (no secrets), `status` (pending, processing, sent, failed), `attempt_count`, `next_attempt_at`, `sent_at` nullable, `last_error` nullable/redacted, timestamps.

Create one delivery record per recipient and event. For the team-wide client-request alert, create one delivery per active member.

### `notifications_preference`
Fields: `id`, `user_id`, `event_type`, `in_app_enabled`, `email_enabled`, timestamps.

Unique constraint: `(user_id, event_type)`. Mandatory operational alerts may override preferences only if the team explicitly decides and documents that policy.

### `audit_auditevent`
Fields: `id`, `actor_id` nullable, `action`, `target_type`, `target_id`, `before_json` nullable, `after_json` nullable, `request_id` nullable, `ip_address` nullable, `created_at`.

Do not store passwords, raw tokens, secret values, or unnecessary personal data in audit snapshots. Restrict update/delete access.

## 8. Portfolio tables

### `portfolio_projectshowcase`
Fields: `id`, `project_id` (one-to-one), `public_title`, `public_summary`, `challenge`, `solution`, `technology_tags` (prefer normalized tags if searchable), `cover_image_key` nullable, `public_url` nullable, `status` (draft, pending_review, approved, published, rejected, unpublished), `submitted_by_id`, `reviewed_by_id` nullable, `published_at` nullable, timestamps.

Require client consent/permission before publishing client-identifying material, screenshots, logos, or confidential project details.

### `portfolio_membershowcase`
Fields: `id`, `user_id` (one-to-one), `public_name`, `public_bio`, `public_title`, `profile_image_key` nullable, `status`, `reviewed_by_id` nullable, `published_at` nullable, timestamps.

Use an explicit allowlist of public fields; never serialize the complete internal member profile.

## 9. Constraints and indexes

Recommended:
- Unique normalized email for user accounts.
- Unique role code.
- Unique `(project_id, user_id)` membership.
- Unique `(template_id, version_number)`.
- Unique `(template_version_id, question_key)`.
- Unique source submission on project where non-null.
- Unique notification delivery idempotency key.
- Index foreign keys used in list filters.
- Index common filters: project status, task status/due date/assignee, submission status/submitted date, expense project/date, notification recipient/read state.
- Add database checks for non-negative money amounts where valid, valid percentages, and date ranges where expressible.
- Use conditional unique constraints for active links/invitations when appropriate.

Avoid adding indexes to every field. Confirm with query patterns and database query plans (`EXPLAIN`).

## 10. Data lifecycle and retention

- Prefer archiving clients/projects over hard deletion once work or finance records exist.
- Preserve payments, expenses, allocations, and audit records according to the team's retention policy.
- Revoke public form links when no longer needed.
- Define retention and deletion handling for abandoned request submissions and uploaded files.
- Support account deactivation without destroying historical task/project attribution.
- Document backup and restore procedures.

## 11. Important unresolved finance decision

Before implementing automatic member-share calculations, the team must agree on:
1. What amount is distributable (total budget, received payments, or revenue after expenses).
2. Whether expenses are deducted before shares.
3. Whether shares are fixed amounts or percentages, or both.
4. Whether the project lead designation or Administrator/Co-Administrator receives a separate share.
5. How refunds, unpaid client balances, and budget changes affect allocations.

Until this is agreed, implement manual proposed allocations with an approval workflow rather than guessing the business formula.
