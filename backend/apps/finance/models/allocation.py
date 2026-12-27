import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from .currency import default_currency_code


class MemberAllocation(models.Model):
    """Agreed distribution of a project amount to one member.

    ``allocated_amount`` is a manual snapshot. The system does not calculate a
    member share from the budget until the team approves a share formula.
    """

    class Basis(models.TextChoices):
        FIXED = "fixed", "Fixed amount"
        PERCENTAGE = "percentage", "Percentage"

    class Status(models.TextChoices):
        PROPOSED = "proposed", "Proposed"
        APPROVED = "approved", "Approved"
        PAID = "paid", "Paid"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.PROTECT,
        related_name="allocations",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="member_allocations",
    )
    basis = models.CharField(max_length=20, choices=Basis.choices)
    basis_value = models.DecimalField(max_digits=14, decimal_places=2)
    allocated_amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, default=default_currency_code)
    description = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PROPOSED,
        db_index=True,
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_member_allocations",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    exception_approved = models.BooleanField(default=False)
    exception_reason = models.TextField(blank=True)
    exception_approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="allocation_exception_approvals",
    )
    exception_approved_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_member_allocations",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "member allocation"
        verbose_name_plural = "member allocations"
        constraints = [
            models.CheckConstraint(
                condition=Q(allocated_amount__gt=0),
                name="finance_allocation_amount_greater_than_zero",
            ),
            models.CheckConstraint(
                condition=Q(basis_value__gt=0),
                name="finance_allocation_basis_value_greater_than_zero",
            ),
            models.CheckConstraint(
                condition=Q(basis="fixed") | Q(basis_value__lte=100),
                name="finance_percentage_allocation_at_most_100",
            ),
        ]
        indexes = [
            models.Index(fields=["project", "status"]),
            models.Index(fields=["user", "status"]),
        ]

    def __str__(self) -> str:
        return f"{self.user_id} allocation {self.allocated_amount} {self.currency}"
