"""Persist enquiry access and contact-reveal events."""

import logging

from .models import EnquiryAccessEvent

logger = logging.getLogger(__name__)


def record_enquiry_access(*, actor, action, enquiry=None, school=None, details=""):
    if actor is None or not getattr(actor, "is_authenticated", False):
        return None
    school_id = school.pk if school is not None else None
    if school_id is None and enquiry is not None:
        school_id = enquiry.school_id
    try:
        return EnquiryAccessEvent.objects.create(
            enquiry=enquiry,
            actor=actor,
            school_id=school_id,
            action=action,
            details=(details or "")[:200],
        )
    except Exception:
        logger.exception("Enquiry access audit could not be saved")
        return None
