import hashlib
import hmac
import secrets
from datetime import timedelta
from urllib.parse import urlparse

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from apps.notifications.services import queue_email
from apps.users.models import SchoolAdminProfile, User

from .models import (
    School,
    SchoolClaimAuditEvent,
    SchoolClaimRequest,
    SchoolClaimVerification,
    SchoolOwnership,
    SchoolOwnershipAuditEvent,
)


class ClaimConflict(APIException):
    status_code = 409
    default_detail = "This claim cannot be completed because the school has an unresolved ownership conflict."
    default_code = "claim_conflict"


class ClaimVerificationError(APIException):
    status_code = 400
    default_detail = "The verification code is incorrect or has expired."
    default_code = "invalid_verification_code"


class ClaimDeliveryUnavailable(APIException):
    status_code = 503
    default_detail = "The verification message could not be sent. Please try again later."
    default_code = "claim_verification_delivery_unavailable"


def _is_super_admin(user):
    return bool(
        user
        and user.is_authenticated
        and (user.is_superuser or user.role == User.ROLE_SUPER_ADMIN)
    )


def create_claim(*, school, applicant, validated_data):
    if applicant.role not in {User.ROLE_SCHOOL_CLAIMANT, User.ROLE_SCHOOL_ADMIN}:
        raise ValidationError({"detail": "Use a school claim applicant or existing school administrator account."})
    if not applicant.is_email_verified:
        raise ValidationError({"detail": "Verify your account email before submitting a school claim."})
    if not school.status:
        raise ValidationError({"detail": "This school is not currently eligible for a claim."})
    try:
        with transaction.atomic():
            school = School.objects.select_for_update().get(pk=school.pk)
            if not school.status:
                raise ValidationError({"detail": "This school is not currently eligible for a claim."})
            other_claims = list(
                SchoolClaimRequest.objects.select_for_update().filter(
                    school=school,
                    status__in=[
                        SchoolClaimRequest.STATUS_PENDING,
                        SchoolClaimRequest.STATUS_NEEDS_INFO,
                    ],
                ).exclude(applicant=applicant)
            )
            has_conflict = bool(other_claims)
            claim = SchoolClaimRequest.objects.create(
                school=school,
                applicant=applicant,
                conflict_detected=has_conflict,
                **validated_data,
            )
            if has_conflict:
                for other_claim in other_claims:
                    other_claim.conflict_detected = True
                    other_claim.save(update_fields=["conflict_detected", "updated_at"])
                    SchoolClaimAuditEvent.objects.create(
                        claim=other_claim,
                        actor=None,
                        action="CONFLICT_DETECTED",
                        previous_status=other_claim.status,
                        new_status=other_claim.status,
                        note="A competing claim was submitted for this school.",
                    )
            SchoolClaimAuditEvent.objects.create(
                claim=claim,
                actor=applicant,
                action="SUBMITTED",
                new_status=claim.status,
                note="Claim application submitted.",
            )
            if (
                applicant.is_email_verified
                and applicant.email.casefold() == claim.official_email.casefold()
            ):
                verified_at = timezone.now()
                SchoolClaimVerification.objects.create(
                    claim=claim,
                    method=SchoolClaimVerification.METHOD_EMAIL,
                    target=claim.official_email,
                    status=SchoolClaimVerification.STATUS_VERIFIED,
                    verified_by=applicant,
                    verified_at=verified_at,
                )
                SchoolClaimAuditEvent.objects.create(
                    claim=claim,
                    actor=applicant,
                    action="EMAIL_VERIFIED",
                    previous_status=claim.status,
                    new_status=claim.status,
                    note="Applicant email was verified through account registration.",
                )
                transaction.on_commit(
                    lambda: _notify_email_verified(
                        claim,
                        SchoolClaimVerification.METHOD_EMAIL,
                    )
                )
            if has_conflict:
                SchoolClaimAuditEvent.objects.create(
                    claim=claim,
                    actor=applicant,
                    action="CONFLICT_DETECTED",
                    previous_status=claim.status,
                    new_status=claim.status,
                    note="A competing claim was already pending for this school.",
                )
            _record_domain_match(claim)
            transaction.on_commit(lambda: _notify_claim_submitted(claim))
            return claim
    except IntegrityError as error:
        raise ValidationError({
            "detail": "You already have an unresolved claim for this school."
        }) from error


def _record_domain_match(claim):
    email_domain = claim.official_email.rsplit("@", 1)[-1].lower().rstrip(".")
    website_host = urlparse(claim.school.website if "://" in claim.school.website else f"https://{claim.school.website}").hostname
    if not website_host:
        return
    website_host = website_host.lower().rstrip(".")
    if email_domain == website_host or email_domain.endswith(f".{website_host}"):
        SchoolClaimVerification.objects.create(
            claim=claim,
            method=SchoolClaimVerification.METHOD_DOMAIN,
            target=email_domain,
            status=SchoolClaimVerification.STATUS_VERIFIED,
            verified_by=claim.applicant,
            verified_at=timezone.now(),
        )
        SchoolClaimAuditEvent.objects.create(
            claim=claim,
            actor=claim.applicant,
            action="DOMAIN_MATCHED",
            note="Official email domain matches the school's published website domain.",
        )


def _notify_claim_submitted(claim):
    school_name = claim.school.school_name
    _create_applicant_notification(
        claim,
        "School claim submitted",
        f"Your request to manage {school_name} has been received.",
        "school_claim",
    )
    queue_email(
        recipient=claim.official_email,
        subject=f"Claim request received for {school_name}",
        notification_type="school_claim_submitted",
        heading="We received your school claim request",
        body=f"Your request to manage {school_name} has been received. Ownership is not granted until BoardingEdu completes its review.",
        action_label="Track your claim",
        action_url=f"{settings.FRONTEND_URL.rstrip('/')}/dashboard/school-claims/",
    )
    from apps.notifications.services import notify_admin_panel_of_school_claim

    notify_admin_panel_of_school_claim(claim)


def issue_claim_code(*, claim, method, target):
    now = timezone.now()
    existing = SchoolClaimVerification.objects.filter(
        claim=claim,
        method=method,
        status=SchoolClaimVerification.STATUS_PENDING,
        created_at__gte=now - timedelta(seconds=60),
    ).exists()
    if existing:
        raise ValidationError({"detail": "Please wait before requesting another verification code."})

    code = f"{secrets.randbelow(1_000_000):06d}"
    digest = _code_digest(claim, method, code)
    with transaction.atomic():
        SchoolClaimVerification.objects.filter(
            claim=claim,
            method=method,
            status=SchoolClaimVerification.STATUS_PENDING,
        ).update(status=SchoolClaimVerification.STATUS_REJECTED, code_digest="")
        verification = SchoolClaimVerification.objects.create(
            claim=claim,
            method=method,
            target=target,
            code_digest=digest,
            expires_at=now + timedelta(minutes=10),
        )
        SchoolClaimAuditEvent.objects.create(
            claim=claim,
            actor=claim.applicant,
            action=f"{method.lower()}_otp_sent",
            note=f"Verification code sent to {target}.",
        )
    from apps.notifications.email_provider import EmailDeliveryError
    from apps.notifications.sms import SmsDeliveryError

    try:
        if method == SchoolClaimVerification.METHOD_EMAIL:
            from apps.notifications.services import send_email_now

            send_email_now(
                recipient=target,
                subject=f"Verify your school claim for {claim.school.school_name}",
                notification_type="school_claim_email_otp",
                heading="Verify your official school email",
                body=f"Your BoardingEdu verification code is {code}. It expires in 10 minutes. This code verifies the email address only; school ownership requires Super Admin approval.",
            )
        else:
            from apps.notifications.sms import queue_application_sms

            if not getattr(settings, "SMS_API_URL", "") or not getattr(settings, "SMS_API_KEY", ""):
                verification.delete()
                raise ValidationError({"detail": "Mobile verification is not configured."})
            queue_application_sms(
                target,
                f"Your BoardingEdu school claim verification code is {code}. It expires in 10 minutes.",
                required=True,
            )
    except (EmailDeliveryError, SmsDeliveryError) as error:
        verification.delete()
        raise ClaimDeliveryUnavailable() from error
    return verification


def verify_claim_code(*, claim, method, code):
    if not code or len(str(code)) != 6 or not str(code).isdigit():
        raise ClaimVerificationError()
    invalid = False
    with transaction.atomic():
        verification = (
            SchoolClaimVerification.objects.select_for_update()
            .filter(
                claim=claim,
                method=method,
                status=SchoolClaimVerification.STATUS_PENDING,
            )
            .order_by("-created_at")
            .first()
        )
        if (
            verification is None
            or verification.expires_at is None
            or verification.expires_at <= timezone.now()
            or verification.attempts >= 5
        ):
            raise ClaimVerificationError()
        verification.attempts += 1
        expected = _code_digest(claim, method, str(code))
        if not hmac.compare_digest(expected, verification.code_digest):
            fields = ["attempts"]
            if verification.attempts >= 5:
                verification.status = SchoolClaimVerification.STATUS_REJECTED
                verification.code_digest = ""
                fields.extend(["status", "code_digest"])
            verification.save(update_fields=fields)
            invalid = True
        else:
            verification.status = SchoolClaimVerification.STATUS_VERIFIED
            verification.code_digest = ""
            verification.verified_at = timezone.now()
            verification.save(
                update_fields=["status", "code_digest", "verified_at", "attempts"]
            )
            SchoolClaimAuditEvent.objects.create(
                claim=claim,
                actor=claim.applicant,
                action=f"{method.lower()}_verified",
                note=f"{method.title()} verification completed.",
            )
            transaction.on_commit(lambda: _notify_email_verified(claim, method))
    if invalid:
        raise ClaimVerificationError()
    return verification


def _code_digest(claim, method, code):
    payload = f"school-claim:{claim.claim_id}:{claim.applicant_id}:{method}:{code}".encode()
    return hmac.new(settings.SECRET_KEY.encode(), payload, hashlib.sha256).hexdigest()


def _notify_email_verified(claim, method):
    if method != SchoolClaimVerification.METHOD_EMAIL:
        return
    _create_applicant_notification(
        claim,
        "Official email verified",
        f"The official email for your {claim.school.school_name} claim is verified.",
        "school_claim",
    )
    queue_email(
        recipient=claim.official_email,
        subject=f"Email verified for {claim.school.school_name}",
        notification_type="school_claim_email_verified",
        heading="Official email verified",
        body=f"The official email address for your claim to {claim.school.school_name} has been verified. This does not grant school ownership; your request remains subject to manual review.",
    )


def transition_claim(*, claim_id, actor, action, note):
    if not _is_super_admin(actor):
        raise ValidationError({"detail": "Only a Super Admin can review school claims."})
    if actor.pk == SchoolClaimRequest.objects.filter(pk=claim_id).values_list(
        "applicant_id", flat=True
    ).first():
        raise ValidationError({"detail": "You cannot approve or review your own claim."})
    with transaction.atomic():
        claim = (
            SchoolClaimRequest.objects.select_for_update()
            .select_related("school", "applicant")
            .get(pk=claim_id)
        )
        school = School.objects.select_for_update().get(pk=claim.school_id)
        previous_status = claim.status
        if action == "INTERNAL_NOTE":
            SchoolClaimAuditEvent.objects.create(
                claim=claim,
                actor=actor,
                action="INTERNAL_NOTE",
                previous_status=previous_status,
                new_status=previous_status,
                note=note.strip(),
                is_internal=True,
            )
            return claim
        if action == "APPROVE":
            _approve_claim(claim, school, actor, note.strip())
            new_status = SchoolClaimRequest.STATUS_APPROVED
            event_action = "APPROVED"
        elif action == "REJECT":
            if claim.status in {SchoolClaimRequest.STATUS_APPROVED, SchoolClaimRequest.STATUS_REJECTED}:
                raise ValidationError({"detail": "This claim has already been resolved."})
            claim.status = SchoolClaimRequest.STATUS_REJECTED
            new_status = claim.status
            event_action = "REJECTED"
        elif action == "REQUEST_DOCUMENTS":
            if claim.status in {SchoolClaimRequest.STATUS_APPROVED, SchoolClaimRequest.STATUS_REJECTED}:
                raise ValidationError({"detail": "This claim has already been resolved."})
            claim.status = SchoolClaimRequest.STATUS_NEEDS_INFO
            new_status = claim.status
            event_action = "DOCUMENTS_REQUESTED"
        else:
            raise ValidationError({"action": "Choose approve, reject, or request documents."})

        claim.reviewed_by = actor
        claim.reviewed_at = timezone.now()
        claim.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])
        SchoolClaimAuditEvent.objects.create(
            claim=claim,
            actor=actor,
            action=event_action,
            previous_status=previous_status,
            new_status=new_status,
            note=note.strip(),
        )
        transaction.on_commit(lambda: _notify_claim_decision(claim, event_action, note.strip()))
        return claim


def _approve_claim(claim, school, actor, note):
    if claim.status not in {SchoolClaimRequest.STATUS_PENDING, SchoolClaimRequest.STATUS_NEEDS_INFO}:
        raise ValidationError({"detail": "Only an unresolved claim can be approved."})
    if SchoolClaimRequest.objects.filter(
        school=school,
        status__in=[SchoolClaimRequest.STATUS_PENDING, SchoolClaimRequest.STATUS_NEEDS_INFO],
    ).exclude(pk=claim.pk).exists():
        raise ClaimConflict()
    if not claim.verifications.filter(
        method=SchoolClaimVerification.METHOD_EMAIL,
        status=SchoolClaimVerification.STATUS_VERIFIED,
    ).exists():
        raise ValidationError({"detail": "Verify the applicant's official email before approval."})
    if not claim.documents.filter(kind="AUTHORIZATION").exists():
        raise ValidationError({"detail": "An authorization letter is required before approval."})
    try:
        profile = SchoolAdminProfile.objects.select_for_update().filter(
            user=claim.applicant
        ).first()
        if profile and profile.school_id != school.pk:
            raise ClaimConflict(
                "This account is already assigned to a different school. Use a separate representative account."
            )
        if claim.applicant.role not in {
            User.ROLE_PARENT,
            User.ROLE_SCHOOL_CLAIMANT,
            User.ROLE_SCHOOL_ADMIN,
        }:
            raise ClaimConflict("This account cannot be assigned a school administrator role.")
        role_before_approval = claim.applicant.role
        if claim.applicant.role in {User.ROLE_PARENT, User.ROLE_SCHOOL_CLAIMANT}:
            claim.applicant.role = User.ROLE_SCHOOL_ADMIN
            claim.applicant.save(update_fields=["role", "updated_at"])
        SchoolAdminProfile.objects.update_or_create(
            user=claim.applicant,
            defaults={"school": school, "designation": claim.get_designation_display()},
        )
        existing_ownership = SchoolOwnership.objects.select_for_update().filter(
            school=school,
            user=claim.applicant,
        ).first()
        previous_ownership_status = existing_ownership.status if existing_ownership else ""
        ownership, _created = SchoolOwnership.objects.update_or_create(
            school=school,
            user=claim.applicant,
            defaults={
                "designation": claim.get_designation_display(),
                "role_before_approval": role_before_approval,
                "status": SchoolOwnership.STATUS_ACTIVE,
                "approval_source": "CLAIM",
                "approved_by": actor,
                "approved_at": timezone.now(),
                "revoked_by": None,
                "revoked_at": None,
                "revocation_note": "",
            },
        )
    except IntegrityError as error:
        raise ClaimConflict() from error

    now = timezone.now()
    SchoolOwnershipAuditEvent.objects.create(
        ownership=ownership,
        actor=actor,
        action="APPROVED",
        previous_status=previous_ownership_status,
        new_status=SchoolOwnership.STATUS_ACTIVE,
        note=note,
    )
    SchoolClaimVerification.objects.get_or_create(
        claim=claim,
        method=SchoolClaimVerification.METHOD_DOCUMENT,
        status=SchoolClaimVerification.STATUS_VERIFIED,
        defaults={
            "target": "Authorization document reviewed",
            "verified_by": actor,
            "verified_at": now,
        },
    )
    SchoolClaimVerification.objects.get_or_create(
        claim=claim,
        method=SchoolClaimVerification.METHOD_MANUAL,
        status=SchoolClaimVerification.STATUS_VERIFIED,
        defaults={
            "target": "Super Admin ownership approval",
            "verified_by": actor,
            "verified_at": now,
        },
    )
    claim.status = SchoolClaimRequest.STATUS_APPROVED
    claim.reviewed_by = actor
    claim.reviewed_at = now


def revoke_ownership(*, ownership_id, actor, note):
    if not _is_super_admin(actor):
        raise ValidationError({"detail": "Only a Super Admin can revoke school ownership."})
    with transaction.atomic():
        ownership = (
            SchoolOwnership.objects.select_for_update()
            .select_related("school", "user")
            .get(pk=ownership_id)
        )
        previous_status = ownership.status
        if previous_status not in {
            SchoolOwnership.STATUS_ACTIVE,
            SchoolOwnership.STATUS_SUSPENDED,
        }:
            raise ValidationError({"detail": "This ownership is not active."})
        ownership.status = SchoolOwnership.STATUS_REVOKED
        ownership.revoked_by = actor
        ownership.revoked_at = timezone.now()
        ownership.revocation_note = note.strip()
        ownership.save(
            update_fields=[
                "status",
                "revoked_by",
                "revoked_at",
                "revocation_note",
                "updated_at",
            ]
        )
        SchoolOwnershipAuditEvent.objects.create(
            ownership=ownership,
            actor=actor,
            action="REVOKED",
            previous_status=previous_status,
            new_status=SchoolOwnership.STATUS_REVOKED,
            note=note.strip(),
        )
        user_update_fields = ["role", "updated_at"]
        if (
            previous_status == SchoolOwnership.STATUS_SUSPENDED
            and ownership.suspended_account_was_active
        ):
            ownership.user.is_active = True
            user_update_fields.append("is_active")
        profile = SchoolAdminProfile.objects.filter(
            user=ownership.user,
            school=ownership.school,
        ).first()
        if profile:
            profile.delete()
        if ownership.user.role == User.ROLE_SCHOOL_ADMIN:
            ownership.user.role = (
                ownership.role_before_approval
                if ownership.approval_source == "CLAIM"
                else User.ROLE_PARENT
            )
            ownership.user.save(update_fields=user_update_fields)
        elif "is_active" in user_update_fields:
            ownership.user.save(update_fields=["is_active", "updated_at"])
        event = SchoolClaimAuditEvent.objects.filter(
            claim__applicant=ownership.user,
            claim__school=ownership.school,
            claim__status=SchoolClaimRequest.STATUS_APPROVED,
        ).order_by("-created_at").first()
        if event:
            SchoolClaimAuditEvent.objects.create(
                claim=event.claim,
                actor=actor,
                action="OWNERSHIP_REVOKED",
                previous_status=SchoolClaimRequest.STATUS_APPROVED,
                new_status=SchoolClaimRequest.STATUS_APPROVED,
                note=note.strip(),
            )
        transaction.on_commit(lambda: _notify_revocation(ownership, note.strip()))
        return ownership


def suspend_ownership(*, ownership_id, actor, reason):
    if not _is_super_admin(actor):
        raise ValidationError({"detail": "Only a Super Admin can suspend school administrator access."})
    if not isinstance(reason, str) or not reason.strip() or len(reason.strip()) > 1000:
        raise ValidationError({"reason": "A suspension reason of 1 to 1000 characters is required."})

    with transaction.atomic():
        ownership = (
            SchoolOwnership.objects.select_for_update()
            .select_related("school", "user")
            .get(pk=ownership_id)
        )
        if ownership.status != SchoolOwnership.STATUS_ACTIVE:
            raise ValidationError({"detail": "Only active school administrator access can be suspended."})

        previous_status = ownership.status
        ownership.status = SchoolOwnership.STATUS_SUSPENDED
        ownership.suspended_by = actor
        ownership.suspended_at = timezone.now()
        ownership.suspension_reason = reason.strip()
        ownership.suspended_account_was_active = ownership.user.is_active
        ownership.user.is_active = False
        ownership.user.auth_token_version += 1
        ownership.user.save(
            update_fields=["is_active", "auth_token_version", "updated_at"]
        )
        from rest_framework_simplejwt.token_blacklist.models import (
            BlacklistedToken,
            OutstandingToken,
        )

        for token in OutstandingToken.objects.filter(user=ownership.user):
            BlacklistedToken.objects.get_or_create(token=token)
        ownership.save(
            update_fields=[
                "status",
                "suspended_by",
                "suspended_at",
                "suspension_reason",
                "suspended_account_was_active",
                "updated_at",
            ]
        )
        SchoolOwnershipAuditEvent.objects.create(
            ownership=ownership,
            actor=actor,
            action="SUSPENDED",
            previous_status=previous_status,
            new_status=ownership.status,
            note=reason.strip(),
        )
        transaction.on_commit(lambda: _notify_ownership_suspended(ownership, reason.strip()))
        return ownership


def reinstate_ownership(*, ownership_id, actor, note=""):
    if not _is_super_admin(actor):
        raise ValidationError({"detail": "Only a Super Admin can reinstate school administrator access."})
    if not isinstance(note, str) or len(note.strip()) > 1000:
        raise ValidationError({"note": "The reinstatement note cannot exceed 1000 characters."})

    with transaction.atomic():
        ownership = (
            SchoolOwnership.objects.select_for_update()
            .select_related("school", "user")
            .get(pk=ownership_id)
        )
        if ownership.status != SchoolOwnership.STATUS_SUSPENDED:
            raise ValidationError({"detail": "Only suspended school administrator access can be reinstated."})

        previous_status = ownership.status
        ownership.status = SchoolOwnership.STATUS_ACTIVE
        ownership.reinstated_by = actor
        ownership.reinstated_at = timezone.now()
        if ownership.suspended_account_was_active:
            ownership.user.is_active = True
            ownership.user.save(update_fields=["is_active", "updated_at"])
        ownership.save(
            update_fields=["status", "reinstated_by", "reinstated_at", "updated_at"]
        )
        audit_note = note.strip() or "School administrator access reinstated."
        SchoolOwnershipAuditEvent.objects.create(
            ownership=ownership,
            actor=actor,
            action="REINSTATED",
            previous_status=previous_status,
            new_status=ownership.status,
            note=audit_note,
        )
        transaction.on_commit(lambda: _notify_ownership_reinstated(ownership, audit_note))
        return ownership


def _notify_claim_decision(claim, action, note):
    if action == "APPROVED":
        subject = f"School claim approved: {claim.school.school_name}"
        heading = "Your school claim was approved"
        body = f"You can now manage {claim.school.school_name} from your School Admin dashboard. {note}".strip()
        action_url = f"{settings.FRONTEND_URL.rstrip('/')}/dashboard/school/"
        action_label = "Open School Admin"
    elif action == "REJECTED":
        subject = f"School claim not approved: {claim.school.school_name}"
        heading = "Your school claim was not approved"
        body = f"Your claim for {claim.school.school_name} was not approved. {note}".strip()
        action_url = f"{settings.FRONTEND_URL.rstrip('/')}/dashboard/school-claims/"
        action_label = "View claim status"
    else:
        subject = f"More information needed for {claim.school.school_name}"
        heading = "Additional documents requested"
        body = f"Please provide more information for your claim to {claim.school.school_name}. {note}".strip()
        action_url = f"{settings.FRONTEND_URL.rstrip('/')}/dashboard/school-claims/"
        action_label = "Update your claim"
    _create_applicant_notification(claim, heading, body, "school_claim")
    queue_email(
        recipient=claim.official_email,
        subject=subject,
        notification_type=f"school_claim_{action.lower()}",
        heading=heading,
        body=body,
        action_label=action_label,
        action_url=action_url,
    )


def _notify_revocation(ownership, note):
    from apps.notifications.models import ParentNotification

    ParentNotification.objects.create(
        user=ownership.user,
        title="School administrator access revoked",
        body=f"Your access to manage {ownership.school.school_name} has been revoked. {note}".strip(),
        kind="school_claim",
    )
    queue_email(
        recipient=ownership.user.email,
        subject=f"School access revoked: {ownership.school.school_name}",
        notification_type="school_claim_ownership_revoked",
        heading="School administrator access revoked",
        body=f"Your access to manage {ownership.school.school_name} has been revoked. {note}".strip(),
    )


def _notify_ownership_suspended(ownership, reason):
    from apps.notifications.models import ParentNotification

    body = (
        f"Your school administrator access for {ownership.school.school_name} has been "
        f"suspended. Reason: {reason}. You can no longer sign in to manage this school. "
        "Contact BoardingEdu support if you believe this decision needs review."
    )
    ParentNotification.objects.create(
        user=ownership.user,
        title="School administrator access suspended",
        body=body,
        kind="school_claim",
    )
    queue_email(
        recipient=ownership.user.email,
        subject=f"School administrator access suspended: {ownership.school.school_name}",
        notification_type="school_admin_access_suspended",
        heading="School administrator access suspended",
        body=body,
    )


def _notify_ownership_reinstated(ownership, note):
    from apps.notifications.models import ParentNotification

    body = (
        f"Your school administrator access for {ownership.school.school_name} has been "
        f"reinstated. {note}".strip()
    )
    ParentNotification.objects.create(
        user=ownership.user,
        title="School administrator access reinstated",
        body=body,
        kind="school_claim",
    )
    queue_email(
        recipient=ownership.user.email,
        subject=f"School administrator access reinstated: {ownership.school.school_name}",
        notification_type="school_admin_access_reinstated",
        heading="School administrator access reinstated",
        body=body,
        action_label="Open School Admin",
        action_url=f"{settings.FRONTEND_URL.rstrip('/')}/dashboard/school/",
    )


def _create_applicant_notification(claim, title, body, kind):
    from apps.notifications.models import ParentNotification

    ParentNotification.objects.create(
        user=claim.applicant,
        title=title[:160],
        body=body,
        kind=kind,
    )
