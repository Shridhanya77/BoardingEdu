"""One-time email codes for parent and school-admin authentication.

Codes live only in Redis, stored as an HMAC. A missing Redis connection
refuses the challenge instead of skipping verification.
"""
import hashlib
import hmac
import json
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.template.loader import render_to_string
from django.utils import timezone

from apps.users.models import User

logger = logging.getLogger(__name__)

OTP_ROLES = {
    User.ROLE_PARENT,
    User.ROLE_SCHOOL_CLAIMANT,
    User.ROLE_SCHOOL_ADMIN,
}
PURPOSES = {
    "register",
    "login",
    "password_reset",
    "email_change",
    "school_change_review",
}


class OtpError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class MemoryOtpStore:
    def __init__(self):
        self.values = {}

    def set(self, key, value, ttl):
        self.values[key] = (value, timezone.now() + timedelta(seconds=ttl))

    def get(self, key):
        item = self.values.get(key)
        if item is None:
            return None
        value, expires = item
        if expires <= timezone.now():
            self.values.pop(key, None)
            return None
        return value

    def delete(self, key):
        self.values.pop(key, None)

    def increment(self, key, ttl):
        current = int(self.get(key) or 0) + 1
        self.set(key, str(current), ttl)
        return current


class RedisOtpStore:
    def __init__(self):
        if not settings.REDIS_URL:
            raise OtpError("otp_store_unavailable")
        from urllib.parse import urlparse
        import os

        host = urlparse(settings.REDIS_URL).hostname or ""
        # Railway's private hostname does not resolve on a local machine, and the
        # DNS lookup hangs longer than the socket timeout.
        if host.endswith(".internal") and not os.getenv("RAILWAY_ENVIRONMENT"):
            raise OtpError("otp_store_unavailable")
        try:
            import redis
            self.client = redis.Redis.from_url(
                settings.REDIS_URL,
                socket_connect_timeout=2,
                socket_timeout=2,
                decode_responses=True,
            )
            self.client.ping()
        except Exception as exc:
            raise OtpError("otp_store_unavailable") from exc

    def set(self, key, value, ttl):
        self.client.set(key, value, ex=ttl)

    def get(self, key):
        return self.client.get(key)

    def delete(self, key):
        self.client.delete(key)

    def increment(self, key, ttl):
        count = self.client.incr(key)
        if count == 1:
            self.client.expire(key, ttl)
        return count


_memory_store = MemoryOtpStore()


class DatabaseOtpStore:
    """Keeps codes when Redis is not running, so the email can still be sent."""

    def _records(self):
        from .models import OtpRecord

        OtpRecord.objects.filter(expires_at__lte=timezone.now()).delete()
        return OtpRecord

    def set(self, key, value, ttl):
        record = self._records()
        record.objects.update_or_create(
            key=key,
            defaults={"value": value, "expires_at": timezone.now() + timedelta(seconds=ttl)},
        )

    def get(self, key):
        row = self._records().objects.filter(key=key).first()
        return row.value if row else None

    def delete(self, key):
        self._records().objects.filter(key=key).delete()

    def increment(self, key, ttl):
        current = int(self.get(key) or 0) + 1
        self.set(key, str(current), ttl)
        return current


def get_store():
    if getattr(settings, "OTP_BACKEND", "redis") == "memory":
        return _memory_store
    if getattr(settings, "OTP_BACKEND", "redis") == "database":
        return DatabaseOtpStore()
    try:
        return RedisOtpStore()
    except OtpError:
        return DatabaseOtpStore()


def generate_code():
    return f"{secrets.randbelow(1_000_000):06d}"


def _digest(user_id, purpose, code, context=""):
    payload = f"{purpose}:{user_id}:{code}"
    if context:
        payload = f"{payload}:{context}"
    return hmac.new(
        settings.SECRET_KEY.encode(),
        payload.encode(),
        hashlib.sha256,
    ).hexdigest()


def _key(user_id, purpose, context=""):
    key = f"otp:{purpose}:{user_id}"
    return f"{key}:{context}" if context else key


def issue_otp(
    user,
    purpose,
    *,
    recipient=None,
    pending_email="",
    client_ip="",
    context="",
):
    if purpose not in PURPOSES:
        raise OtpError("invalid_purpose")
    store = get_store()
    cooldown_key = f"otp:cooldown:{purpose}:{user.pk}"
    if store.get(cooldown_key):
        raise OtpError("cooldown")
    address = recipient or user.email
    if not address:
        raise OtpError("email_missing")
    if client_ip:
        ip_count = store.increment(f"otp:ip:{purpose}:{client_ip}", 3600)
        if ip_count > 20:
            raise OtpError("rate_limited")
    account_count = store.increment(f"otp:account:{purpose}:{user.pk}", 900)
    if account_count > 8:
        raise OtpError("rate_limited")
    code = generate_code()
    record = json.dumps({
        "digest": _digest(user.pk, purpose, code, context),
        "attempts": 0,
        "pending_email": pending_email,
        "context": context,
    })
    store.set(_key(user.pk, purpose, context), record, settings.OTP_EXPIRY_SECONDS)
    store.set(cooldown_key, "1", settings.OTP_RESEND_COOLDOWN)
    try:
        _send(address, purpose, code)
    except Exception:
        store.delete(_key(user.pk, purpose))
        store.delete(cooldown_key)
        raise
    return None


def verify_otp(user, purpose, code, *, context=""):
    if purpose not in PURPOSES or not code or len(str(code)) != 6:
        raise OtpError("invalid_code")
    store = get_store()
    raw = store.get(_key(user.pk, purpose, context))
    if not raw:
        raise OtpError("expired")
    record = json.loads(raw)
    if record.get("attempts", 0) >= settings.OTP_MAX_ATTEMPTS:
        store.delete(_key(user.pk, purpose))
        raise OtpError("too_many_attempts")
    expected = _digest(user.pk, purpose, str(code), context)
    if not hmac.compare_digest(expected, record.get("digest", "")):
        record["attempts"] = record.get("attempts", 0) + 1
        store.set(
            _key(user.pk, purpose, context),
            json.dumps(record),
            settings.OTP_EXPIRY_SECONDS,
        )
        if record["attempts"] >= settings.OTP_MAX_ATTEMPTS:
            store.delete(_key(user.pk, purpose, context))
            raise OtpError("too_many_attempts")
        raise OtpError("invalid_code")
    store.delete(_key(user.pk, purpose, context))
    return record


def _send(recipient, purpose, code):
    from .email_provider import EmailDeliveryError
    from .models import EmailDelivery

    subjects = {
        "register": "Verify your BoardingEdu email",
        "login": "Your BoardingEdu sign-in code",
        "password_reset": "Your BoardingEdu password reset code",
        "email_change": "Confirm your new BoardingEdu email",
        "school_change_review": "Confirm a school change in BoardingEdu",
    }
    subject = subjects[purpose]
    headings = {
        "register": "Verify your email",
        "login": "Your sign-in code",
        "password_reset": "Reset your password",
        "email_change": "Confirm your new email",
        "school_change_review": "Confirm your school change",
    }
    sender_name = ""
    sender_email = ""
    reply_to = ""
    site_name = "BoardingEdu"
    site_url = settings.FRONTEND_URL
    support_email = ""
    text = (
        f"Your BoardingEdu verification code is {code}. "
        "It expires in 5 minutes. If you did not request it, ignore this email."
    )
    html = f"<p>Your BoardingEdu verification code is <strong>{code}</strong>.</p><p>It expires in 5 minutes.</p>"
    if purpose == "school_change_review":
        text = (
            f"Your school change verification code is {code}. "
            "Enter it in your school admin workspace to confirm your pending submission. "
            "It expires in 5 minutes. If you did not request it, ignore this email."
        )
        html = (
            f"<p>Your school change verification code is <strong>{code}</strong>.</p>"
            "<p>Enter it in your school admin workspace to confirm your pending submission. "
            "It expires in 5 minutes.</p>"
        )
    try:
        from apps.website.models import EmailTemplate, SiteSettings
        from apps.website.services import OTP_TEMPLATE_KEYS, render_email_template

        template = EmailTemplate.objects.filter(
            key=OTP_TEMPLATE_KEYS[purpose],
            status=EmailTemplate.STATUS_PUBLISHED,
        ).first()
        if template is not None:
            site = SiteSettings.load()
            site_name = site.website_name or "BoardingEdu"
            site_url = site.canonical_url or site.website_url or settings.FRONTEND_URL
            support_email = site.support_email or ""
            minutes = max(1, int(settings.OTP_EXPIRY_SECONDS / 60))
            rendered_subject, rendered_text, rendered_html = render_email_template(template, {
                "user_name": "",
                "user_email": recipient,
                "otp_code": code,
                "site_name": site_name,
                "site_url": site_url,
                "support_email": support_email,
                "expiry_minutes": minutes,
            })
            if code in rendered_text and "expir" in rendered_text.lower():
                subject, text, html = rendered_subject, rendered_text, rendered_html or html
            sender_name = template.sender_name.strip()
            sender_email = template.sender_email.strip()
            reply_to = template.reply_to.strip()
            if not sender_name:
                sender_name = site_name
            if not reply_to:
                reply_to = support_email.strip()
    except Exception:
        logger.error("OTP email template could not be rendered; the built-in message was used")
    from apps.website.services import sanitize_html

    html = render_to_string(
        "emails/otp.html",
        {
            "heading": headings[purpose],
            "message_html": sanitize_html(html),
            "logo_url": f"{settings.FRONTEND_URL.rstrip('/')}/BoardingEdu_LOGO.jpeg",
            "site_name": site_name,
            "site_url": site_url,
            "support_email": support_email,
        },
    )
    delivery = EmailDelivery.objects.create(
        recipient=recipient,
        subject=subject,
        notification_type=f"otp_{purpose}",
    )
    try:
        from .email_provider import get_otp_email_provider

        message_id = get_otp_email_provider().send(
            recipient=recipient,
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
        logger.error(
            "OTP email send failed | delivery_id=%s recipient=%s purpose=%s error_code=%s",
            delivery.delivery_id,
            recipient,
            purpose,
            exc.error_code,
        )
        raise OtpError(exc.error_code) from exc
    delivery.status = EmailDelivery.Status.ACCEPTED
    delivery.provider_message_id = message_id or ""
    delivery.save(update_fields=["status", "provider_message_id", "updated_at"])
