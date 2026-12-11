import base64
import hashlib
import hmac
import json
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.website.models import EmailTemplate, SiteSettings

from .models import EmailDelivery
from .otp import _send
from .services import _render_and_send


class OtpEmailTemplateTests(TestCase):
    @override_settings(
        FRONTEND_URL="https://boardingedu.example",
        OTP_EXPIRY_SECONDS=300,
    )
    @patch("apps.notifications.email_provider.get_otp_email_provider")
    def test_otp_email_uses_branded_layout_and_logo(self, get_provider):
        get_provider.return_value.send.return_value = "provider-message-id"

        _send("parent@example.test", "register", "123456")

        html = get_provider.return_value.send.call_args.kwargs["html"]
        self.assertIn(
            'src="https://boardingedu.example/BoardingEdu_LOGO.jpeg"',
            html,
        )
        self.assertIn("Verify your email", html)
        self.assertIn("123456", html)
        self.assertIn("It expires in 5 minutes.", html)
        self.assertIn("For your security, never share this code", html)

    @override_settings(
        FRONTEND_URL="https://boardingedu.example",
        OTP_EXPIRY_SECONDS=300,
    )
    @patch("apps.notifications.email_provider.get_otp_email_provider")
    def test_all_otp_purposes_use_branded_email_layout(self, get_provider):
        get_provider.return_value.send.return_value = "provider-message-id"

        for purpose in ("register", "login", "password_reset", "email_change"):
            with self.subTest(purpose=purpose):
                _send("parent@example.test", purpose, "654321")
                html = get_provider.return_value.send.call_args.kwargs["html"]
                self.assertIn(
                    'src="https://boardingedu.example/BoardingEdu_LOGO.jpeg"',
                    html,
                )
                self.assertIn("654321", html)
                self.assertIn("It expires in 5 minutes.", html)


class EmailTemplateRenderingTests(TestCase):
    def test_all_auth_and_transactional_email_types_have_published_templates(self):
        required = {
            "email_verification_otp",
            "login_otp",
            "forgot_password_otp",
            "email_change_verification",
            "password_reset",
            "password_reset_notification",
            "admission_enquiry_confirmation",
            "school_admission_enquiry",
            "platform_admission_enquiry",
            "school_admin_notification",
            "school_staff_notification",
            "parent_account_notification",
            "saved_search_alert",
            "admission_opening_alert",
        }
        published = set(
            EmailTemplate.objects.filter(
                status=EmailTemplate.STATUS_PUBLISHED,
                key__in=required,
            ).values_list("key", flat=True)
        )
        self.assertSetEqual(published, required)

    @override_settings(FRONTEND_URL="https://boardingedu.example/")
    @patch("apps.notifications.services.get_email_provider")
    def test_published_template_customizes_content_inside_branded_shell(self, get_provider):
        get_provider.return_value.send.return_value = "provider-message-id"
        site = SiteSettings.load()
        site.support_email = "support@boardingedu.example"
        site.save(update_fields=["support_email"])
        template = EmailTemplate.objects.get(key="admission_enquiry_confirmation")
        template.subject = "Custom {site_name}: {heading}"
        template.html_content = "<h2>{heading}</h2><p>{body}</p>"
        template.text_content = "{body}"
        template.variables = [
            "site_name",
            "heading",
            "body",
            "action_label",
            "action_url",
            "unsubscribe_url",
            "support_email",
        ]
        template.save()
        delivery = EmailDelivery.objects.create(
            recipient="parent@example.test",
            subject="Fallback subject",
            notification_type="admission_enquiry_confirmation",
        )

        result = _render_and_send(
            delivery,
            heading="Enquiry received",
            body="Your enquiry is on its way.",
            action_label="Open your parent dashboard",
            action_url="https://boardingedu.example/dashboard/parent/",
        )

        self.assertEqual(result.status, EmailDelivery.Status.ACCEPTED)
        sent = get_provider.return_value.send.call_args.kwargs
        self.assertEqual(sent["subject"], "Custom BoardingEdu: Enquiry received")
        self.assertIn(
            'src="https://boardingedu.example/BoardingEdu_LOGO.jpeg"',
            sent["html"],
        )
        self.assertIn("<h2>Enquiry received</h2>", sent["html"])
        self.assertIn("Your enquiry is on its way.", sent["html"])
        self.assertIn(
            'href="https://boardingedu.example/dashboard/parent/"',
            sent["html"],
        )
        self.assertIn("support@boardingedu.example", sent["html"])
        self.assertIn("Your enquiry is on its way.", sent["text"])
        self.assertIn("Open your parent dashboard", sent["text"])


class EmailDeliveryWebhookTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_email_otp_endpoints_are_removed(self):
        for path, data in (
            ("/api/notifications/send-otp/", {"email": "parent@example.test"}),
            ("/api/notifications/resend-otp/", {"email": "parent@example.test"}),
            (
                "/api/notifications/verify-otp/",
                {"email": "parent@example.test", "otp": "123456"},
            ),
        ):
            with self.subTest(path=path):
                response = self.client.post(path, data, format="json")
                self.assertEqual(response.status_code, 404)

    @override_settings(RESEND_WEBHOOK_SECRET="")
    def test_resend_webhook_requires_a_configured_secret(self):
        response = self.client.post(
            "/api/notifications/resend-webhook/",
            {"type": "email.delivered", "data": {"email_id": "message-id"}},
            format="json",
        )
        self.assertEqual(response.status_code, 503)

    def test_signed_resend_webhook_tracks_delivery_and_bounce_events(self):
        secret_bytes = b"webhook-test-secret"
        secret = "whsec_" + base64.b64encode(secret_bytes).decode("ascii")
        delivery = EmailDelivery.objects.create(
            recipient="parent@example.test",
            subject="Test",
            notification_type="test",
            status=EmailDelivery.Status.ACCEPTED,
            provider_message_id="resend-message-id",
        )
        timestamp = str(int(timezone.now().timestamp()))

        def post_event(event_type):
            payload = json.dumps({
                "type": event_type,
                "data": {"email_id": "resend-message-id"},
            }).encode()
            webhook_id = "webhook-event-id"
            signed = f"{webhook_id}.{timestamp}.".encode() + payload
            signature = base64.b64encode(
                hmac.new(secret_bytes, signed, hashlib.sha256).digest()
            ).decode("ascii")
            return self.client.post(
                "/api/notifications/resend-webhook/",
                payload,
                content_type="application/json",
                HTTP_SVIX_ID=webhook_id,
                HTTP_SVIX_TIMESTAMP=timestamp,
                HTTP_SVIX_SIGNATURE=f"v1,{signature}",
            )

        with override_settings(RESEND_WEBHOOK_SECRET=secret):
            delivered = post_event("email.delivered")
            self.assertEqual(delivered.status_code, 200, delivered.data)
            delivery.refresh_from_db()
            self.assertEqual(delivery.status, EmailDelivery.Status.DELIVERED)

            delivery.status = EmailDelivery.Status.ACCEPTED
            delivery.save(update_fields=["status"])
            bounced = post_event("email.bounced")
            self.assertEqual(bounced.status_code, 200, bounced.data)
            delivery.refresh_from_db()
            self.assertEqual(delivery.status, EmailDelivery.Status.BOUNCED)
