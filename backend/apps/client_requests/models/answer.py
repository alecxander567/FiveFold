import uuid

from django.db import models

from .question import Question
from .submission import Submission


class Answer(models.Model):
    """The validated answer to one question in a submission.

    The question key and label are snapshotted so old answers stay readable if
    the template changes later.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    submission = models.ForeignKey(
        Submission,
        on_delete=models.CASCADE,
        related_name="answers",
    )
    question = models.ForeignKey(
        Question,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="answers",
    )
    question_key = models.CharField(max_length=64)
    question_label = models.CharField(max_length=255)
    answer_json = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "question_key")
        verbose_name = "answer"
        verbose_name_plural = "answers"
        constraints = [
            models.UniqueConstraint(
                fields=["submission", "question_key"],
                name="unique_answer_key_per_submission",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.question_key} for {self.submission_id}"
