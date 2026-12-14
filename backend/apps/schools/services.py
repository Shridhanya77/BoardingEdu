from django.db import transaction
from django.utils import timezone

from .models import (
    School,
    SchoolOwnership,
    SchoolOwnershipAuditEvent,
    SchoolVerificationEvent,
)


class SchoolVerificationError(ValueError):
    def __init__(self, field, message):
        self.field = field
        super().__init__(message)


@transaction.atomic
def set_school_verification_status(*, school_id, actor, new_status, note):
    allowed_statuses = {choice[0] for choice in School.VERIFICATION_CHOICES}
    if not isinstance(new_status, str) or new_status not in allowed_statuses:
        raise SchoolVerificationError("status", "Choose a valid verification status.")
    if not isinstance(note, str) or not note.strip() or len(note.strip()) > 1000:
        raise SchoolVerificationError(
            "note",
            "A note of 1 to 1000 characters is required.",
        )

    school = School.objects.select_for_update().get(pk=school_id)
    previous_status = school.verification_status
    if previous_status == new_status:
        raise SchoolVerificationError(
            "status",
            "The school already has this verification status.",
        )

    school.verification_status = new_status
    update_fields = ["verification_status", "updated_at"]
    if new_status == "VERIFIED":
        school.status = True
        update_fields.append("status")
        if not school.published_at:
            school.published_at = timezone.now()
            update_fields.append("published_at")
    elif previous_status == "VERIFIED":
        school.status = False
        update_fields.append("status")

    school.save(update_fields=update_fields)
    event = SchoolVerificationEvent.objects.create(
        school=school,
        previous_status=previous_status,
        new_status=new_status,
        note=note.strip(),
        actor=actor,
    )
    if new_status == "VERIFIED":
        for profile in school.school_admin_profiles.select_related("user").all():
            ownership, created = SchoolOwnership.objects.get_or_create(
                school=school,
                user=profile.user,
                defaults={
                    "designation": (profile.designation or "School Administrator")[:40],
                    "role_before_approval": "PARENT",
                    "status": SchoolOwnership.STATUS_ACTIVE,
                    "approval_source": "REGISTRATION",
                    "approved_by": actor,
                    "approved_at": timezone.now(),
                },
            )
            if created:
                SchoolOwnershipAuditEvent.objects.create(
                    ownership=ownership,
                    actor=actor,
                    action="APPROVED",
                    new_status=SchoolOwnership.STATUS_ACTIVE,
                    note=note.strip(),
                )
    return school, event
