"""Plain-text email templates for outbox deliveries.

Templates only read safe context values. They never include passwords or
account tokens. The one-time password reset code is included only in the
email sent to the account owner. Missing values fall back to neutral text so
an email is still safe to send.
"""


def render_email(template_key: str, context: dict) -> tuple[str, str]:
    if template_key == "client_request_submitted":
        name = context.get("submitted_name") or "A prospect"
        form_name = context.get("template_name") or "a request form"
        email = context.get("submitted_email") or "not provided"
        phone = context.get("submitted_phone") or "not provided"
        subject = f"New client request from {name}"
        body = "\n".join(
            [
                f"A new client request was submitted through {form_name}.",
                "",
                f"Name: {name}",
                f"Email: {email}",
                f"Phone: {phone}",
                "",
                "Sign in to the workspace to review the request.",
            ]
        )
        return subject, body

    if template_key == "client_request_requirements":
        name = context.get("submitted_name") or "A prospect"
        form_name = context.get("template_name") or "a request form"
        email = context.get("submitted_email") or "not provided"
        phone = context.get("submitted_phone") or "not provided"
        answers = context.get("answers") or []
        lines = [
            f"A new project request was submitted through {form_name}.",
            "",
            f"Name: {name}",
            f"Email: {email}",
            f"Phone: {phone}",
            "",
            "Project requirements:",
        ]
        if isinstance(answers, list) and answers:
            for item in answers:
                if isinstance(item, dict):
                    lines.append(f"- {item.get('label', 'Question')}: {item.get('value', '')}")
        else:
            lines.append("No answers were recorded.")
        lines.extend(["", "Sign in to the workspace to review the request."])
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

    subject = "Team notification"
    body = context.get("message") or "You have a new notification in the workspace."
    return subject, body
