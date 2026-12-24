import uuid

from django.conf import settings
from django.db import models


class PasswordResetCode(models.Model):
    """One-time password reset code sent to an account email.

    Only a hash of the code is stored. Codes expire, allow limited attempts,
    and become invalid after one successful reset.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="password_reset_codes",
    )
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "password reset code"
        verbose_name_plural = "password reset codes"
        indexes = [
            models.Index(fields=["user", "used_at", "expires_at"]),
        ]

    def __str__(self) -> str:
        return f"Password reset code for {self.user_id}"
