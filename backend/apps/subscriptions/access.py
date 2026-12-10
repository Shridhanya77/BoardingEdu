"""Decide whether a viewer may receive lead contact details.

The check uses the school's subscription rows. A school administrator cannot
turn it on by sending a flag from the browser.

`lead_access` on SubscriptionPlan is the entitlement
`view_parent_contact_details`. Plan names are never hard-coded.
"""
from django.utils import timezone

from apps.users.models import User

from .models import SchoolSubscription

ENTITLEMENT_VIEW_PARENT_CONTACT = "view_parent_contact_details"
CONTACT_LOCKED_LABEL = "Available with an eligible subscription"


def _own_school_id(user):
    if getattr(user, "role", None) != User.ROLE_SCHOOL_ADMIN:
        return None
    try:
        return user.school_admin_profile.school_id
    except Exception:
        return None


def refresh_expired(school_id):
    if school_id is None:
        return
    SchoolSubscription.objects.filter(
        school_id=school_id,
        status=SchoolSubscription.STATUS_ACTIVE,
        expires_at__lte=timezone.now(),
    ).update(status=SchoolSubscription.STATUS_EXPIRED)


def _active_queryset(school):
    refresh_expired(school.pk)
    now = timezone.now()
    return SchoolSubscription.objects.select_related("plan").filter(
        school=school,
        status=SchoolSubscription.STATUS_ACTIVE,
        starts_at__lte=now,
        expires_at__gt=now,
        plan__status=True,
    )


def active_subscription(school):
    """Latest in-term subscription, whether or not it includes contact access."""
    if school is None:
        return None
    return _active_queryset(school).order_by("-expires_at").first()


def current_subscription(school):
    """Active subscription that includes view_parent_contact_details."""
    if school is None:
        return None
    return (
        _active_queryset(school)
        .filter(plan__lead_access=True)
        .order_by("-expires_at")
        .first()
    )


def school_has_entitlement(school, entitlement):
    if entitlement != ENTITLEMENT_VIEW_PARENT_CONTACT:
        return False
    return current_subscription(school) is not None


def latest_subscription(school):
    if school is None:
        return None
    refresh_expired(school.pk)
    return (
        SchoolSubscription.objects.select_related("plan")
        .filter(school=school)
        .order_by("-created_at")
        .first()
    )


def _within_quota(subscription, enquiry):
    quota = subscription.plan.lead_quota
    if not quota:
        return True
    from apps.admissions.models import AdmissionEnquiry

    allowed = AdmissionEnquiry.objects.filter(school_id=enquiry.school_id).order_by(
        "-created_at"
    ).values_list("pk", flat=True)[:quota]
    return enquiry.pk in set(allowed)


def viewer_can_see_contacts(user, enquiry):
    if not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False):
        return True
    role = getattr(user, "role", None)
    if role in (User.ROLE_SUPER_ADMIN, User.ROLE_STAFF_ADMIN):
        return True
    if role != User.ROLE_SCHOOL_ADMIN:
        return False
    own_school_id = _own_school_id(user)
    if own_school_id is None or enquiry.school_id != own_school_id:
        return False
    if not school_has_entitlement(enquiry.school, ENTITLEMENT_VIEW_PARENT_CONTACT):
        return False
    subscription = current_subscription(enquiry.school)
    if subscription is None:
        return False
    return _within_quota(subscription, enquiry)


def _iso(value):
    return value.isoformat() if value else None


def subscription_summary(school):
    contact = current_subscription(school)
    current_any = active_subscription(school)
    latest = latest_subscription(school)
    chosen = current_any or latest
    entitled = contact is not None
    if chosen is None:
        return {
            "active": False,
            "subscription_active": False,
            "status": "NONE",
            "plan_name": "",
            "plan_id": None,
            "starts_at": None,
            "expires_at": None,
            "lead_access": False,
            "view_parent_contact_details": False,
            "entitlements": [],
            "lead_quota": None,
        }
    return {
        "active": entitled,
        "subscription_active": current_any is not None,
        "status": chosen.status if current_any is None else current_any.status,
        "plan_name": (current_any or chosen).plan.name,
        "plan_id": str((current_any or chosen).plan_id),
        "starts_at": _iso((current_any or chosen).starts_at),
        "expires_at": _iso((current_any or chosen).expires_at),
        "lead_access": entitled,
        "view_parent_contact_details": entitled,
        "entitlements": [ENTITLEMENT_VIEW_PARENT_CONTACT] if entitled else [],
        "lead_quota": contact.plan.lead_quota if contact is not None else (current_any or chosen).plan.lead_quota,
    }
