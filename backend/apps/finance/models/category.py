import uuid

from django.db import models


class ExpenseCategory(models.Model):
    """Categorized project or operational cost (hosting, domain, and so on)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=50, unique=True)
    is_active = models.BooleanField(default=True)
    is_recurring = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)
        verbose_name = "expense category"
        verbose_name_plural = "expense categories"

    def __str__(self) -> str:
        return self.name
