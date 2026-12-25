import uuid

from django.conf import settings
from django.db import models

from .task import Task


class TaskCompletion(models.Model):
    """Text-only completion proof submitted by an assignee, plus its review.

    At most one pending submission per task is enforced by the completion
    service under a row lock on the task (MySQL has no partial unique
    constraints). Declined submissions are never overwritten; a new row is
    created when the assignee resubmits.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        DECLINED = "declined", "Declined"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name="completions",
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="submitted_task_completions",
    )
    documentation = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_task_completions",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "task completion"
        verbose_name_plural = "task completions"
        indexes = [
            models.Index(fields=["task", "status"]),
        ]

    def __str__(self) -> str:
        return f"{self.status} completion for {self.task_id}"
