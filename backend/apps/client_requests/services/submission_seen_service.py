"""Per-member unseen submission badge state."""

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.client_requests.models import Submission, SubmissionSeenState


def _unseen_submissions(*, user: User):
    state = SubmissionSeenState.objects.filter(user=user).first()
    queryset = Submission.objects.all()
    if state is not None:
        queryset = queryset.filter(submitted_at__gt=state.last_seen_at)
    return queryset


def get_unseen_submission_count(*, user: User) -> int:
    return _unseen_submissions(user=user).count()


def mark_submissions_seen(*, user: User) -> int:
    """Mark current submissions as seen once the Client requests section opens."""
    with transaction.atomic():
        updated = _unseen_submissions(user=user).count()
        SubmissionSeenState.objects.update_or_create(
            user=user,
            defaults={"last_seen_at": timezone.now()},
        )
    return updated
