"""Optional SMS hook for application updates.

Messages are sent only when SMS_API_URL and SMS_API_KEY are configured.
Otherwise the call is recorded as skipped and the in-dashboard notice still stands.
"""
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

class SmsDeliveryError(Exception):
    """Raised when a required SMS could not be handed to the configured provider."""


def queue_application_sms(phone, message, *, required=False):
    url = getattr(settings, "SMS_API_URL", "") or ""
    key = getattr(settings, "SMS_API_KEY", "") or ""
    if not phone or not url or not key:
        logger.info("SMS notification skipped because no SMS provider is configured.")
        if required:
            raise SmsDeliveryError("SMS provider is not configured.")
        return False
    try:
        response = requests.post(
            url,
            json={"to": phone, "message": message[:320]},
            headers={"Authorization": f"Bearer {key}"},
            timeout=5,
        )
        response.raise_for_status()
    except requests.RequestException as error:
        logger.warning("SMS notification could not be delivered.")
        if required:
            raise SmsDeliveryError("SMS provider could not deliver the message.") from error
        return False
    return True
