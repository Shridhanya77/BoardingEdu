import logging

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.template.loader import render_to_string
from django.urls import reverse
from kombu.exceptions import OperationalError
from redis.exceptions import RedisError

from .email_provider import TEMPORARY_EMAIL_ERRORS, EmailDeliveryError, get_email_provider
from .models import AdminPanelNotification, EmailDelivery

logger = logging.getLogger(__name__)


def _create_admin_panel_notifications(*, title, body, url, school_id=None, school_url=""):
    from apps.users.models import User

    platform_admins = User.objects.filter(is_active=True).filter(
        Q(is_superuser=True)
        | Q(role__in=(User.ROLE_STAFF_ADMIN, User.ROLE_SUPER_ADMIN))
    )
    recipients = {user.pk: user for user in platform_admins}
    if school_id is not None:
        school_admins = User.objects.filter(
            is_active=True,
            role=User.ROLE_SCHOOL_ADMIN,
            school_admin_profile__school_id=school_id,
        )
        recipients.update({user.pk: user for user in school_admins})

    notices = []
    for user in recipients.values():
        is_platform_admin = user.is_superuser or user.role in {
            User.ROLE_STAFF_ADMIN,
            User.ROLE_SUPER_ADMIN,
        }
        notices.append(
            AdminPanelNotification(
                recipient=user,
                school_id=(
                    school_id
                    if user.role == User.ROLE_SCHOOL_ADMIN and not is_platform_admin
                    else None
                ),
                title=title,
                body=body,
                url=url if is_platform_admin else school_url,
            )
        )
    return AdminPanelNotification.objects.bulk_create(notices)


def notify_admin_panel_of_enquiry(enquiry):
    detail_url = reverse(
        "admin:admissions_admissionenquiry_change",
        args=[enquiry.pk],
    )
    return _create_admin_panel_notifications(
        school_id=enquiry.school_id,
        title="New admission enquiry",
        body=f"{enquiry.school.school_name} received enquiry {enquiry.enquiry_code}.",
        url=detail_url,
        school_url=detail_url,
    )


def notify_admin_panel_of_counselling_request(counselling_request):
    school = counselling_request.preferred_school
    school_name = school.school_name if school else ""
    body = "A new counselling request was submitted."
    if school_name:
        body = f"A new counselling request was submitted for {school_name}."

    return _create_admin_panel_notifications(
        school_id=counselling_request.preferred_school_id,
        title="New counselling request",
        body=f"{body} Reference: {counselling_request.reference}.",
        url=reverse(
            "admin:admissions_counsellingrequest_change",
            args=[counselling_request.pk],
        ),
    )


def notify_admin_panel_of_school_claim(claim):
    """Notify only Super Admins about a new school ownership claim."""
    from apps.users.models import User

    url = reverse(
        "admin:schools_schoolclaimrequest_review",
        args=[claim.pk],
    )
    administrators = User.objects.filter(is_active=True).filter(
        Q(is_superuser=True) | Q(role=User.ROLE_SUPER_ADMIN)
    )
    AdminPanelNotification.objects.bulk_create(
        [
            AdminPanelNotification(
                recipient=user,
                title="New school claim request",
                body=f"{claim.applicant_name} submitted a claim for {claim.school.school_name}.",
                url=url,
            )
            for user in administrators
        ]
    )
    for user in administrators:
        if user.email:
            queue_email(
                recipient=user.email,
                subject=f"School claim request: {claim.school.school_name}",
                notification_type="school_claim_admin_submitted",
                heading="A new school claim needs review",
                body=f"{claim.applicant_name} submitted a claim for {claim.school.school_name}. Review the application and supporting documents in the School Claim Requests queue.",
                action_label="Review claim",
                action_url=f"{settings.PUBLIC_BACKEND_URL.rstrip('/')}{url}",
            )


def _render_and_send(delivery, *, heading, body, action_label="", action_url="", unsubscribe_url=""):
    from apps.website.models import SiteSettings

    site = SiteSettings.load()
    frontend_url = settings.FRONTEND_URL.rstrip("/")
    context = {
        "heading": heading,
        "body": body,
        "action_label": action_label,
        "action_url": action_url,
        "unsubscribe_url": unsubscribe_url,
        "logo_url": f"{frontend_url}/BoardingEdu_LOGO.jpeg",
        "frontend_url": frontend_url,
        "site_url": site.canonical_url or site.website_url or frontend_url,
        "site_name": site.website_name or "BoardingEdu",
        "tagline": site.tagline or "Helping families find the right school",
        "support_email": site.support_email or "",
        "custom_html": "",
        "custom_text": "",
    }
    subject = delivery.subject
    effective_recipient = delivery.recipient
    sender_name = ""
    sender_email = ""
    reply_to = ""
    try:
        from apps.website.models import EmailTemplate
        from apps.website.services import render_email_template

        template = EmailTemplate.objects.filter(
            key=delivery.notification_type,
            status=EmailTemplate.STATUS_PUBLISHED,
        ).first()
        if template is not None:
            rendered_subject, rendered_text, rendered_html = render_email_template(template, context)
            subject = rendered_subject or subject
            context["custom_text"] = rendered_text
            context["custom_html"] = rendered_html
            if template.recipient_override and delivery.notification_type not in {
                "password_reset",
                "password_reset_notification",
                "otp_register",
                "otp_login",
                "otp_password_reset",
                "otp_email_change",
            }:
                effective_recipient = template.recipient_override
            sender_name = template.sender_name.strip()
            sender_email = template.sender_email.strip()
            reply_to = template.reply_to.strip()
            if not sender_name:
                sender_name = SiteSettings.load().website_name or "BoardingEdu"
            if not reply_to:
                reply_to = (SiteSettings.load().support_email or "").strip()
    except Exception:
        logger.error("CMS email template skipped for notification_type=%s", delivery.notification_type)
    text = render_to_string("emails/notification.txt", context)
    html = render_to_string("emails/notification.html", context)
    try:
        message_id = get_email_provider().send(
            recipient=effective_recipient,
            subject=subject,
            text=text,
            html=html,
            idempotency_key=str(delivery.delivery_id),
            sender_name=sender_name,
            sender_email=sender_email,
            reply_to=reply_to,
        )
    except EmailDeliveryError as exc:
        delivery.status = EmailDelivery.Status.FAILED
        delivery.error_code = exc.error_code
        delivery.save(update_fields=["status", "error_code", "updated_at"])
        logger.warning(
            "Transactional email delivery failed",
            extra={"delivery_id": str(delivery.delivery_id), "error_code": exc.error_code},
        )
        raise

    delivery.status = EmailDelivery.Status.ACCEPTED
    delivery.provider_message_id = message_id
    delivery.error_code = ""
    delivery.save(update_fields=["status", "provider_message_id", "error_code", "updated_at"])
    return delivery


def send_email_now(
    *,
    recipient,
    subject,
    notification_type,
    heading,
    body,
    action_label="",
    action_url="",
    unsubscribe_url="",
):
    delivery = EmailDelivery.objects.create(
        recipient=recipient,
        subject=subject,
        notification_type=notification_type,
    )
    return _render_and_send(
        delivery,
        heading=heading,
        body=body,
        action_label=action_label,
        action_url=action_url,
        unsubscribe_url=unsubscribe_url,
    )


def _existing_delivery(enquiry, recipient, notification_type):
    if enquiry is None:
        return None
    return (
        EmailDelivery.objects.filter(
            enquiry=enquiry,
            recipient=recipient,
            notification_type=notification_type,
        )
        .order_by("-created_at")
        .first()
    )


def queue_email(
    *,
    recipient,
    subject,
    notification_type,
    heading,
    body,
    action_label="",
    action_url="",
    unsubscribe_url="",
    enquiry=None,
    audience="",
):
    recipient = (recipient or "").strip()
    existing = _existing_delivery(enquiry, recipient, notification_type)
    if existing is not None and existing.status in (
        EmailDelivery.Status.PENDING,
        EmailDelivery.Status.ACCEPTED,
        EmailDelivery.Status.DELIVERED,
    ):
        return existing
    if existing is not None and existing.status == EmailDelivery.Status.FAILED:
        if existing.error_code not in TEMPORARY_EMAIL_ERRORS:
            return existing
        existing.status = EmailDelivery.Status.PENDING
        existing.error_code = ""
        existing.save(update_fields=["status", "error_code", "updated_at"])
        delivery = existing
    else:
        try:
            with transaction.atomic():
                delivery = EmailDelivery.objects.create(
                    recipient=recipient,
                    subject=subject[:200],
                    notification_type=notification_type,
                    enquiry=enquiry,
                    audience=audience,
                )
        except IntegrityError:
            return _existing_delivery(enquiry, recipient, notification_type)
    from .tasks import deliver_email

    if settings.REDIS_IS_AVAILABLE:
        try:
            deliver_email.delay(
                str(delivery.delivery_id),
                heading,
                body,
                action_label,
                action_url,
                unsubscribe_url,
            )
        except (OperationalError, RedisError) as exc:
            delivery.status = EmailDelivery.Status.FAILED
            delivery.error_code = "queue_unavailable"
            delivery.save(update_fields=["status", "error_code", "updated_at"])
            logger.error(
                "Could not queue transactional email",
                extra={"delivery_id": str(delivery.delivery_id)},
                exc_info=exc,
            )
    else:
        try:
            _render_and_send(
                delivery,
                heading=heading,
                body=body,
                action_label=action_label,
                action_url=action_url,
                unsubscribe_url=unsubscribe_url,
            )
        except EmailDeliveryError as exc:
            logger.info(
                "Non-critical notification was not delivered",
                extra={
                    "delivery_id": str(delivery.delivery_id),
                    "error_code": exc.error_code,
                },
            )
    return delivery


def send_password_reset_notification(recipient):
    return queue_email(
        recipient=recipient,
        subject="Password reset requested for BoardingEdu",
        notification_type="password_reset_notification",
        heading="Password reset requested",
        body="A password reset was requested for your BoardingEdu account. If this was not you, secure your account and contact support.",
        action_label="Visit BoardingEdu",
        action_url=settings.FRONTEND_URL,
    )


def _linked_enquiry(enquiry_code):
    from apps.admissions.models import AdmissionEnquiry

    return (
        AdmissionEnquiry.objects.select_related("school", "parent_profile__user")
        .filter(enquiry_code=enquiry_code)
        .first()
    )


def _admin_enquiry_url(enquiry):
    if enquiry is None:
        path = reverse("admin:admissions_admissionenquiry_changelist")
    else:
        path = reverse(
            "admin:admissions_admissionenquiry_change",
            args=[enquiry.pk],
        )
    return f"{settings.PUBLIC_BACKEND_URL.rstrip('/')}{path}"


def send_admission_enquiry_confirmation(recipient, school_name, enquiry_code):
    from .enquiry_mail import format_submitted, parent_acknowledgement

    enquiry = _linked_enquiry(enquiry_code)
    parent_name = "Parent"
    submitted = ""
    if enquiry is not None:
        from apps.admissions.contacts import parent_contact_details

        parent_name = parent_contact_details(enquiry)["name"] or "Parent"
        school_name = enquiry.school.school_name or school_name
        submitted = format_submitted(enquiry.created_at)
    subject, heading, body = parent_acknowledgement(
        parent_name=parent_name,
        school_name=school_name,
        enquiry_code=enquiry_code,
        submitted_at=submitted,
    )
    try:
        return queue_email(
            recipient=recipient,
            subject=subject,
            notification_type="admission_enquiry_confirmation",
            heading=heading,
            body=body,
            action_label="Open your parent dashboard",
            action_url=f"{settings.FRONTEND_URL}/dashboard/parent/",
            enquiry=enquiry,
            audience="PARENT",
        )
    except Exception:
        logger.exception("Parent enquiry acknowledgement could not be queued")
        return None


def send_school_enquiry_notification(recipient, school_name, enquiry_code):
    from .enquiry_mail import format_submitted, school_notification

    enquiry = _linked_enquiry(enquiry_code)
    parent_name = "Parent"
    message = ""
    submitted = ""
    if enquiry is not None:
        from apps.admissions.contacts import parent_contact_details

        parent_name = parent_contact_details(enquiry)["name"] or "Parent"
        school_name = enquiry.school.school_name or school_name
        message = enquiry.message or ""
        submitted = format_submitted(enquiry.created_at)
    dashboard_url = f"{settings.FRONTEND_URL.rstrip('/')}/dashboard/school/enquiries/"
    subject, heading, body = school_notification(
        enquiry_code=enquiry_code,
        parent_name=parent_name,
        school_name=school_name,
        submitted_at=submitted,
        message=message,
        dashboard_url=dashboard_url,
    )
    try:
        return queue_email(
            recipient=recipient,
            subject=subject,
            notification_type="school_admission_enquiry",
            heading=heading,
            body=body,
            action_label="View Enquiry",
            action_url=dashboard_url,
            enquiry=enquiry,
            audience="SCHOOL",
        )
    except Exception:
        logger.exception("School enquiry notification could not be queued")
        return None


def send_platform_enquiry_notification(recipient, school_name, enquiry_code):
    from .enquiry_mail import format_submitted, platform_notification

    enquiry = _linked_enquiry(enquiry_code)
    parent_name = ""
    parent_email = ""
    parent_phone = ""
    message = ""
    submitted = ""
    if enquiry is not None:
        from apps.admissions.contacts import parent_contact_details

        contact = parent_contact_details(enquiry)
        parent_name = contact["name"]
        parent_email = contact["email"]
        parent_phone = contact["phone"]
        school_name = enquiry.school.school_name or school_name
        message = enquiry.message or ""
        submitted = format_submitted(enquiry.created_at)
    subject, heading, body = platform_notification(
        enquiry_code=enquiry_code,
        parent_name=parent_name,
        parent_email=parent_email,
        parent_phone=parent_phone,
        school_name=school_name,
        message=message,
        submitted_at=submitted,
    )
    try:
        return queue_email(
            recipient=recipient,
            subject=subject,
            notification_type="platform_admission_enquiry",
            heading=heading,
            body=body,
            action_label="Review enquiries",
            action_url=_admin_enquiry_url(enquiry),
            enquiry=enquiry,
            audience="PLATFORM",
        )
    except Exception:
        logger.exception("Platform enquiry notification could not be queued")
        return None


def send_school_admin_notification(recipient, subject, body):
    return queue_email(
        recipient=recipient,
        subject=subject,
        notification_type="school_admin_notification",
        heading="School account notification",
        body=body,
        action_label="Open your school account",
        action_url=f"{settings.FRONTEND_URL}/dashboard/school/",
    )


def send_school_staff_notification(recipient, subject, body):
    return queue_email(
        recipient=recipient,
        subject=subject,
        notification_type="school_staff_notification",
        heading="School staff account notification",
        body=body,
        action_label="Visit BoardingEdu",
        action_url=settings.FRONTEND_URL,
    )


def send_parent_account_notification(recipient, subject, body):
    return queue_email(
        recipient=recipient,
        subject=subject,
        notification_type="parent_account_notification",
        heading="Parent account notification",
        body=body,
        action_label="Open your account",
        action_url=f"{settings.FRONTEND_URL}/dashboard/parent/",
    )
