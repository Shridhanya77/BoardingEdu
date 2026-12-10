from django.db import transaction
from django.utils import timezone

from apps.schools.models import School
from .models import Review, ReviewCountAudit, ReviewModerationEvent


@transaction.atomic
def moderate_review(review_id, administrator, action, reason=""):
    review = Review.objects.select_for_update().get(pk=review_id)
    School.objects.select_for_update().get(pk=review.school_id)
    if action in (ReviewModerationEvent.ACTION_APPROVED, ReviewModerationEvent.ACTION_REJECTED):
        if review.status != Review.STATUS_PENDING:
            return None
    elif action == ReviewModerationEvent.ACTION_REMOVED:
        reason = (reason or "").strip()
        if not reason:
            raise ValueError("A reason is required to remove a review.")
        if review.status == Review.STATUS_REMOVED:
            return None
    else:
        raise ValueError("Unsupported review moderation action.")

    decided_at = timezone.now()
    review.status = {
        ReviewModerationEvent.ACTION_APPROVED: Review.STATUS_APPROVED,
        ReviewModerationEvent.ACTION_REJECTED: Review.STATUS_REJECTED,
        ReviewModerationEvent.ACTION_REMOVED: Review.STATUS_REMOVED,
    }[action]
    review.moderated_by = administrator
    review.moderated_at = decided_at
    review.save(
        update_fields=["status", "moderated_by", "moderated_at", "updated_at"]
    )
    ReviewModerationEvent.objects.create(
        review=review,
        action=action,
        reason=(reason or "").strip(),
        administrator=administrator,
        created_at=decided_at,
    )
    return review


@transaction.atomic
def record_review_count_reconciliation(
    school,
    previous_count,
    corrected_count,
    reason,
    documentation,
    administrator,
):
    reason = (reason or "").strip()
    documentation = (documentation or "").strip()
    if not reason:
        raise ValueError("A correction reason is required.")
    if not documentation:
        raise ValueError("Supporting documentation is required.")
    if previous_count == corrected_count:
        raise ValueError("The previous and corrected counts must differ.")

    School.objects.select_for_update().get(pk=school.pk)
    actual_count = Review.objects.filter(
        school=school,
        status=Review.STATUS_APPROVED,
        is_verified=True,
    ).count()
    if corrected_count != actual_count:
        raise ValueError(
            "The corrected count must match the current verified review records."
        )
    return ReviewCountAudit.objects.create(
        school=school,
        previous_count=previous_count,
        corrected_count=corrected_count,
        reason=reason,
        documentation=documentation,
        administrator=administrator,
    )
