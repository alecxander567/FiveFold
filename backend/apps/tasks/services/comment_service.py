"""Task comment service."""

from django.db import transaction
from django.http import HttpRequest

from apps.accounts.models import User
from apps.projects.services.activity_service import record_project_activity
from apps.tasks.models import TaskComment
from apps.tasks.services.task_service import assert_can_view_task, get_task
from common.exceptions import DomainError

MAX_COMMENT_LENGTH = 5000


def add_task_comment(
    *,
    actor: User,
    task_id: object,
    body: str,
    request: HttpRequest | None = None,
) -> TaskComment:
    task = get_task(task_id)
    assert_can_view_task(actor, task)
    text = (body or "").strip()
    if not text:
        raise DomainError("Comment body is required.")
    if len(text) > MAX_COMMENT_LENGTH:
        raise DomainError("Comment is too long.")
    with transaction.atomic():
        comment = TaskComment.objects.create(task=task, author=actor, body=text)
        record_project_activity(
            project=task.project,
            actor=actor,
            action="task.comment_added",
            summary=f"Comment added to task {task.title}.",
            metadata={"task_id": str(task.id), "comment_id": str(comment.id)},
            request=request,
        )
    return comment
