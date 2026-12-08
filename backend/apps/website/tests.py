from django.test import TestCase
from rest_framework.test import APIClient

from apps.users.models import User
from .models import BrandingSettings, LegalDocument, SiteSettings


class WebsiteControlCenterTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.super_admin = User.objects.create_user(
            username="cms-super",
            password="test-password",
            role=User.ROLE_SUPER_ADMIN,
            is_staff=True,
            is_superuser=True,
        )
        self.staff = User.objects.create_user(
            username="cms-staff",
            password="test-password",
            role=User.ROLE_STAFF_ADMIN,
            is_staff=True,
        )

    def test_public_configuration_and_legal_document_are_readable(self):
        response = self.client.get("/api/website/public/config/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("branding", response.json())
        self.assertIn("footer", response.json())

        legal = LegalDocument.objects.create(
            document_type="PRIVACY",
            title="Privacy Policy",
            slug="privacy-test",
            content="Test policy",
            status=LegalDocument.STATUS_PUBLISHED,
        )
        response = self.client.get(f"/api/website/legal/{legal.slug}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["title"], "Privacy Policy")

    def test_unauthorized_roles_cannot_change_platform_settings(self):
        self.client.force_authenticate(self.staff)
        response = self.client.patch(
            "/api/website/settings/1/",
            {"website_name": "Unauthorized"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_super_admin_can_update_branding_and_settings(self):
        BrandingSettings.load()
        SiteSettings.load()
        self.client.force_authenticate(self.super_admin)

        response = self.client.patch(
            "/api/website/branding/1/",
            {"brand_name": "Updated BoardingEdu", "primary_color": "#123456"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["brand_name"], "Updated BoardingEdu")
