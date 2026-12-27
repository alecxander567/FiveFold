import uuid

from django.conf import settings
from django.db import models

from .currency import default_currency_code


class ProjectBudget(models.Model):
    """Current agreed project budget. Changes are kept in BudgetRevision rows."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.OneToOneField(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="budget",
    )
    approved_amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, default=default_currency_code)
    notes = models.TextField(blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_project_budgets",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "project budget"
        verbose_name_plural = "project budgets"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(approved_amount__gte=0),
                name="finance_budget_amount_not_negative",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.project_id} budget {self.approved_amount} {self.currency}"


class BudgetRevision(models.Model):
    """Immutable record of each approved budget amount."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    budget = models.ForeignKey(
        ProjectBudget,
        on_delete=models.CASCADE,
        related_name="revisions",
    )
    revision_number = models.PositiveIntegerField()
    previous_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )
    new_amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, default=default_currency_code)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_budget_revisions",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-revision_number",)
        verbose_name = "budget revision"
        verbose_name_plural = "budget revisions"
        constraints = [
            models.UniqueConstraint(
                fields=["budget", "revision_number"],
                name="unique_budget_revision_number",
            ),
            models.CheckConstraint(
                condition=models.Q(new_amount__gte=0),
                name="finance_budget_revision_amount_not_negative",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.budget_id} revision {self.revision_number}"
