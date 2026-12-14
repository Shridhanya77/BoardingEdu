from django.db import transaction
from django.utils import timezone

from apps.notifications.otp import OtpError, issue_otp, verify_otp
from apps.users.models import User
from apps.users.school_admin_scope import assigned_school_id, school_admin_is_approved

from .models import SchoolContentChange, SchoolProfileChange


OTP_PURPOSE = "school_change_review"
CHANGE_MODELS = {
    "profile": SchoolProfileChange,
    "content": SchoolContentChange,
}


def _change_for_type(change_type, change_id, *, submitted_by=None, lock=False):
    model = CHANGE_MODELS.get(change_type)
    if model is None:
        raise ValueError("This school change type is not supported.")
    queryset = model.objects.select_related("school", "submitted_by")
    if lock:
        queryset = queryset.select_for_update()
    filters = {"pk": change_id, "status": model.STATUS_PENDING}
    if submitted_by is not None:
        filters["submitted_by"] = submitted_by
    change = queryset.filter(**filters).first()
    if change is None:
        raise ValueError("This school submission is no longer awaiting review.")
    return change


def _otp_context(change_type, change):
    email = (change.submitted_by.email or "").strip().lower()
    return f"{change_type}:{change.pk}:{change.submitted_at.isoformat()}:{email}"


def send_school_change_code(change_type, change_id):
    change = _change_for_type(change_type, change_id)
    if change.verification_confirmed_at:
        raise ValueError("The school admin has already confirmed this submission.")

    school_admin = change.submitted_by
    if (
        school_admin.role != User.ROLE_SCHOOL_ADMIN
        or not school_admin_is_approved(school_admin)
        or assigned_school_id(school_admin) != change.school_id
    ):
        raise ValueError("This submission is not assigned to an active school admin.")
    if not school_admin.email or not school_admin.is_email_verified:
        raise ValueError(
            "The school admin must have a verified account email before a code can be sent."
        )

    issue_otp(
        school_admin,
        OTP_PURPOSE,
        recipient=school_admin.email,
        context=_otp_context(change_type, change),
    )
    change.verification_sent_at = timezone.now()
    change.save(update_fields=["verification_sent_at"])
    return school_admin.email


@transaction.atomic
def confirm_school_change_code(user, change_type, change_id, code):
    change = _change_for_type(
        change_type,
        change_id,
        submitted_by=user,
        lock=True,
    )
    if not school_admin_is_approved(user) or assigned_school_id(user) != change.school_id:
        raise ValueError("Only the assigned, active school admin can confirm this submission.")
    if change.verification_confirmed_at:
        raise ValueError("This school submission has already been confirmed.")
    if not change.verification_sent_at:
        raise ValueError("A verification code has not been sent for this submission.")

    verify_otp(
        user,
        OTP_PURPOSE,
        code,
        context=_otp_context(change_type, change),
    )
    change.verification_confirmed_at = timezone.now()
    change.verification_confirmed_by = user
    change.save(
        update_fields=["verification_confirmed_at", "verification_confirmed_by"]
    )
    return change


def school_change_is_confirmed(change):
    return bool(
        change.verification_confirmed_at
        and change.verification_confirmed_by_id == change.submitted_by_id
    )
