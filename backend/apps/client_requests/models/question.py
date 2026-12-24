import uuid

from django.db import models

from .template import TemplateVersion


class Question(models.Model):
    """One question inside a template version.

    Normalized question rows are the single source of truth for a version.
    Choice questions store options as a list of
    ``{"value": str, "label": str, "description": str}`` objects.
    """

    class QuestionType(models.TextChoices):
        SHORT_TEXT = "short_text", "Short text"
        LONG_TEXT = "long_text", "Long text"
        SINGLE_CHOICE = "single_choice", "Single choice"
        MULTIPLE_CHOICE = "multiple_choice", "Multiple choice"
        YES_NO = "yes_no", "Yes/no"

    CHOICE_TYPES = (QuestionType.SINGLE_CHOICE, QuestionType.MULTIPLE_CHOICE)
    TEXT_TYPES = (QuestionType.SHORT_TEXT, QuestionType.LONG_TEXT)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    template_version = models.ForeignKey(
        TemplateVersion,
        on_delete=models.CASCADE,
        related_name="questions",
    )
    key = models.SlugField(max_length=64)
    label = models.CharField(max_length=255)
    help_text = models.TextField(blank=True)
    question_type = models.CharField(max_length=20, choices=QuestionType.choices)
    is_required = models.BooleanField(default=False)
    position = models.PositiveIntegerField()
    options_json = models.JSONField(default=list, blank=True)
    validation_json = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("position", "created_at")
        verbose_name = "question"
        verbose_name_plural = "questions"
        constraints = [
            models.UniqueConstraint(
                fields=["template_version", "key"],
                name="unique_question_key_per_version",
            ),
            models.UniqueConstraint(
                fields=["template_version", "position"],
                name="unique_question_position_per_version",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.key} ({self.question_type})"
