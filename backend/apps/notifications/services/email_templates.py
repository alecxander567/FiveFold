"""Email templates for outbox deliveries.

Templates only read safe context values. They never include passwords or
account tokens. The one-time password reset code is included only in the
email sent to the account owner. Missing values fall back to neutral text so
an email is still safe to send.

Client request emails have both a plain-text body and an HTML body with bold
section headings and divider lines. Other templates stay plain text.
"""

from html import escape

from django.conf import settings


def render_email(template_key: str, context: dict) -> tuple[str, str]:
    if template_key == "client_request_submitted":
        name = context.get("submitted_name") or "A prospect"
        form_name = context.get("template_name") or "a request form"
        email = context.get("submitted_email") or "not provided"
        phone = (context.get("submitted_phone") or "").strip()
        subject = f"New client request from {name}"
        contact_lines = [f"Name: {name}", f"Email: {email}"]
        if phone:
            contact_lines.append(f"Phone: {phone}")
        body = "\n".join(
            [
                f"A new client request was submitted through {form_name}.",
                "",
                *contact_lines,
                "",
                "Sign in to the workspace to review the request.",
                f"Open workspace: {_workspace_url()}",
            ]
        )
        return subject, body

    if template_key == "client_request_requirements":
        name = context.get("submitted_name") or "A prospect"
        form_name = context.get("template_name") or "a request form"
        email = context.get("submitted_email") or "not provided"
        phone = (context.get("submitted_phone") or "").strip()
        answers = context.get("answers") or []
        contact_lines = [f"Name: {name}", f"Email: {email}"]
        if phone:
            contact_lines.append(f"Phone: {phone}")
        lines = [
            f"A new project request was submitted through {form_name}.",
            "",
            *contact_lines,
            "",
            "Project requirements:",
        ]
        if isinstance(answers, list) and answers:
            for item in answers:
                if isinstance(item, dict):
                    lines.append(f"- {item.get('label', 'Question')}: {item.get('value', '')}")
        else:
            lines.append("No answers were recorded.")
        lines.extend(
            [
                "",
                "Sign in to the workspace to review the request.",
                f"Open workspace: {_workspace_url()}",
            ]
        )
        subject = f"New project requirements from {name}"
        return subject, "\n".join(lines)

    if template_key == "password_reset_code":
        name = context.get("full_name") or "there"
        code = context.get("code") or "------"
        minutes = context.get("expires_minutes") or 10
        subject = "Your password reset code"
        body = "\n".join(
            [
                f"Hi {name},",
                "",
                f"Your password reset code is: {code}",
                "",
                f"This code expires in {minutes} minutes.",
                "Enter it on the forgot password page to set a new password.",
                "Do not share this code with anyone.",
                "If you did not request a password reset, you can ignore this email.",
            ]
        )
        return subject, body

    if template_key == "project_member_added":
        project_name = context.get("project_name") or "a project"
        role = context.get("project_role") or "member"
        subject = f"You were added to {project_name}"
        body = "\n".join(
            [
                f"You were added to the project {project_name} as {role}.",
                "",
                "Sign in to the workspace to view the project.",
            ]
        )
        return subject, body

    if template_key in ("task_assigned", "task_reassigned"):
        task_title = context.get("task_title") or "a task"
        project_name = context.get("project_name") or "a project"
        due_date = context.get("due_date") or "not set"
        action = "assigned to" if template_key == "task_assigned" else "reassigned to"
        subject = f"Task {action} you: {task_title}"
        body = "\n".join(
            [
                f"You were {action} the task {task_title} in project {project_name}.",
                "",
                f"Due date: {due_date}",
                "Sign in to the workspace to view the task.",
            ]
        )
        return subject, body

    if template_key == "task_list_assigned":
        project_name = context.get("project_name") or "a project"
        titles = context.get("task_titles") or []
        count = context.get("task_count") or (len(titles) if isinstance(titles, list) else 1)
        due_date = context.get("due_date") or "not set"
        subject = f"You were assigned {count} task(s) in {project_name}"
        lines = [
            f"You were assigned {count} task(s) in project {project_name}.",
            "",
            "Task list:",
        ]
        if isinstance(titles, list):
            for index, title in enumerate(titles, start=1):
                lines.append(f"{index}. {title}")
        lines.extend(
            [
                "",
                f"Shared due date: {due_date}",
                "Sign in to the workspace to open your to-do list "
                "and submit completion for each task.",
            ]
        )
        return subject, "\n".join(lines)

    if template_key == "task_completion_approved":
        task_title = context.get("task_title") or "a task"
        project_name = context.get("project_name") or "a project"
        subject = f"Task completion approved: {task_title}"
        body = "\n".join(
            [
                f"Your completion documentation for the task {task_title} "
                f"in project {project_name} was approved.",
                "",
                "The task is marked Done. Sign in to the workspace to view it.",
            ]
        )
        return subject, body

    if template_key == "task_completion_declined":
        task_title = context.get("task_title") or "a task"
        project_name = context.get("project_name") or "a project"
        notes = context.get("review_notes") or "No notes were provided."
        subject = f"Task completion declined: {task_title}"
        body = "\n".join(
            [
                f"Your completion documentation for the task {task_title} "
                f"in project {project_name} was declined.",
                "",
                "Review notes:",
                notes,
                "",
                "The task returned to In Progress. Address the notes and resubmit.",
            ]
        )
        return subject, body

    if template_key in ("task_due_soon", "task_overdue"):
        task_title = context.get("task_title") or "a task"
        project_name = context.get("project_name") or "a project"
        due_date = context.get("due_date") or "not set"
        if template_key == "task_due_soon":
            subject = f"Task due soon: {task_title}"
            lead = f"The task {task_title} in project {project_name} is due soon."
        else:
            subject = f"Task overdue: {task_title}"
            lead = f"The task {task_title} in project {project_name} is overdue."
        body = "\n".join(
            [
                lead,
                "",
                f"Due date: {due_date}",
                "Sign in to the workspace to update the task.",
            ]
        )
        return subject, body

    if template_key == "workspace_update":
        return context.get("title") or "Workspace update", context.get(
            "message"
        ) or "Open the workspace for details."

    subject = "Team notification"
    body = context.get("message") or "You have a new notification in the workspace."
    return subject, body


_BODY_FONT = "font-family:Arial,Helvetica,sans-serif;color:#1f1f1f;"
_HEADING_STYLE = (
    "margin:0 0 12px 0;font-size:13px;font-weight:700;letter-spacing:0.08em;"
    "text-transform:uppercase;color:#1f1f1f;"
)
_CELL_LABEL_STYLE = (
    "padding:8px 12px 8px 0;border-bottom:1px solid #e5e0d8;width:110px;"
    "font-size:14px;font-weight:700;color:#1f1f1f;vertical-align:top;"
)
_CELL_VALUE_STYLE = (
    "padding:8px 0;border-bottom:1px solid #e5e0d8;font-size:14px;color:#333333;vertical-align:top;"
)


def _workspace_url() -> str:
    base = (getattr(settings, "FRONTEND_FORM_BASE_URL", "") or "").rstrip("/")
    return f"{base}/?workspace=1"


def _html_text(value: object) -> str:
    return escape(str(value if value not in (None, "") else "not provided")).replace("\n", "<br>")


def _html_shell(*, title: str, subtitle: str, sections: str) -> str:
    action_url = escape(_workspace_url(), quote=True)
    return (
        "<!doctype html>"
        '<html lang="en"><body style="margin:0;padding:24px;background-color:#f5f3ef;'
        f'{_BODY_FONT}">'
        '<div style="max-width:640px;margin:0 auto;background-color:#ffffff;'
        'border:1px solid #e5e0d8;border-radius:12px;overflow:hidden;">'
        '<div style="padding:24px 28px 16px 28px;border-bottom:2px solid #1f1f1f;">'
        f'<h1 style="margin:0;font-size:20px;font-weight:700;color:#1f1f1f;">{escape(title)}</h1>'
        f'<p style="margin:6px 0 0 0;font-size:14px;color:#555555;">{escape(subtitle)}</p>'
        "</div>"
        f'<div style="padding:20px 28px 24px 28px;">{sections}'
        '<p style="margin:24px 0 0 0;padding-top:16px;border-top:1px solid #e5e0d8;">'
        f'<a href="{action_url}" style="display:inline-block;padding:12px 20px;'
        "background-color:#1f1f1f;color:#ffffff;font-size:14px;font-weight:700;"
        'text-decoration:none;border-radius:8px;">Open workspace</a></p>'
        '<p style="margin:14px 0 0 0;font-size:13px;color:#555555;">'
        "Sign in to the workspace to review the request."
        "</p>"
        "</div></div></body></html>"
    )


def _contact_section(name: object, email: object, phone: object) -> str:
    rows: list[tuple[str, object]] = [("Name", name), ("Email", email)]
    if str(phone or "").strip():
        rows.append(("Phone", phone))
    cells = "".join(
        f'<tr><td style="{_CELL_LABEL_STYLE}">{label}</td>'
        f'<td style="{_CELL_VALUE_STYLE}">{_html_text(value)}</td></tr>'
        for label, value in rows
    )
    return (
        f'<h2 style="{_HEADING_STYLE}">Contact details</h2>'
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" '
        f'style="border-collapse:collapse;margin:0 0 20px 0;">{cells}</table>'
    )


def render_email_html(template_key: str, context: dict) -> str | None:
    """Return an HTML email body for client request templates, else ``None``."""
    if template_key == "client_request_submitted":
        form_name = context.get("template_name") or "a request form"
        sections = _contact_section(
            context.get("submitted_name") or "A prospect",
            context.get("submitted_email"),
            context.get("submitted_phone"),
        )
        return _html_shell(
            title="New client request",
            subtitle=f"Submitted through {form_name}",
            sections=sections,
        )

    if template_key == "client_request_requirements":
        form_name = context.get("template_name") or "a request form"
        answers = context.get("answers") or []
        items: list[str] = []
        if isinstance(answers, list) and answers:
            for item in answers:
                if isinstance(item, dict):
                    label = item.get("label", "Question")
                    value = item.get("value", "")
                    items.append(
                        '<div style="padding:12px 0;border-bottom:1px solid #e5e0d8;">'
                        '<p style="margin:0 0 4px 0;font-size:13px;font-weight:700;'
                        f'color:#1f1f1f;">{escape(str(label))}</p>'
                        '<p style="margin:0;font-size:14px;line-height:1.5;'
                        f'color:#333333;">{_html_text(value)}</p>'
                        "</div>"
                    )
        else:
            items.append(
                '<p style="margin:0;font-size:14px;color:#555555;">No answers were recorded.</p>'
            )
        sections = (
            _contact_section(
                context.get("submitted_name") or "A prospect",
                context.get("submitted_email"),
                context.get("submitted_phone"),
            )
            + f'<h2 style="{_HEADING_STYLE}">Project requirements</h2>'
            + "".join(items)
        )
        return _html_shell(
            title="New project requirements",
            subtitle=f"Submitted through {form_name}",
            sections=sections,
        )

    return None
