import logging

from celery import shared_task

from .email_provider import TEMPORARY_EMAIL_ERRORS, EmailDeliveryError
from .models import EmailDelivery
from .services import _render_and_send

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def deliver_email(self, delivery_id, heading, body, action_label="", action_url="", unsubscribe_url=""):
    try:
        delivery = EmailDelivery.objects.get(delivery_id=delivery_id)
        if delivery.status in (EmailDelivery.Status.ACCEPTED, EmailDelivery.Status.DELIVERED):
            return
        delivery.attempt_count = delivery.attempt_count + 1
        delivery.save(update_fields=["attempt_count", "updated_at"])
        _render_and_send(
            delivery,
            heading=heading,
            body=body,
            action_label=action_label,
            action_url=action_url,
            unsubscribe_url=unsubscribe_url,
        )
    except EmailDeliveryError as exc:
        if exc.error_code not in TEMPORARY_EMAIL_ERRORS or self.request.retries >= self.max_retries:
            logger.error(
                "Email delivery retries exhausted",
                extra={"delivery_id": delivery_id, "error_code": exc.error_code},
            )
            raise
        raise self.retry(exc=exc, countdown=2 ** (self.request.retries + 1))


@shared_task
def deliver_saved_search_alerts():
    """Periodic task: email parents when new schools match their saved searches."""
    from .matching import run_saved_search_alerts

    return run_saved_search_alerts()

