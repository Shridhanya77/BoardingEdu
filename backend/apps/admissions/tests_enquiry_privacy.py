"""Subscription privacy, routing, and enquiry notification tests."""
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.admissions.models import AdmissionEnquiry, EnquiryAccessEvent
from apps.fees.models import AcademicYear
from apps.geography.models import City, Country, State
from apps.notifications.email_provider import EmailDeliveryError
from apps.notifications.models import EmailDelivery
from apps.notifications.services import (
    send_admission_enquiry_confirmation,
    send_platform_enquiry_notification,
    send_school_enquiry_notification,
)
from apps.schools.models import School
from apps.subscriptions.models import SchoolSubscription, SubscriptionPlan
from apps.users.models import SchoolAdminProfile, User


@override_settings(
    EMAIL_PROVIDER="resend",
    RESEND_API_KEY="",
    BREVO_API_KEY="",
    BREVO_SENDER_EMAIL="",
    REDIS_IS_AVAILABLE=False,
)
class EnquiryPrivacyTests(TestCase):
    def setUp(self):
        country = Country.objects.create(country_code="IN", country_name="India", slug="india-enq")
        state = State.objects.create(country=country, state_code="KA", state_name="Karnataka", slug="ka-enq")
        city = City.objects.create(state=state, city_code="BLR", city_name="Bengaluru", slug="blr-enq")
        self.school = School.objects.create(
            school_code="ENQ-OWN",
            school_name="Enquiry School",
            slug="enquiry-school",
            country=country,
            state=state,
            city=city,
            address="Bengaluru",
            email="office@enquiry-school.test",
            verification_status="VERIFIED",
        )
        self.other = School.objects.create(
            school_code="ENQ-OTHER",
            school_name="Other Enquiry School",
            slug="other-enquiry-school",
            country=country,
            state=state,
            city=city,
            address="Mysuru",
            verification_status="VERIFIED",
        )
        self.year = AcademicYear.objects.create(
            year_code="2026-27-enq",
            year_name="2026-27",
            start_date=timezone.now().date(),
            end_date=timezone.now().date() + timedelta(days=300),
            is_current=True,
            status=True,
        )
        self.school_admin = User.objects.create_user(
            username="enq-school-admin",
            email="admin@enquiry-school.test",
            password="secret-pass",
            role=User.ROLE_SCHOOL_ADMIN,
        )
        SchoolAdminProfile.objects.create(user=self.school_admin, school=self.school, designation="Principal")
        self.other_admin = User.objects.create_user(
            username="enq-other-admin",
            email="admin@other-enquiry.test",
            password="secret-pass",
            role=User.ROLE_SCHOOL_ADMIN,
        )
        SchoolAdminProfile.objects.create(user=self.other_admin, school=self.other, designation="Principal")
        self.superuser = User.objects.create_user(
            username="enq-super",
            email="platform@enquiry.test",
            password="secret-pass",
            role=User.ROLE_SUPER_ADMIN,
            is_staff=True,
        )
        self.parent = User.objects.create_user(
            username="enq-parent",
            email="parent-ack@enquiry.test",
            password="secret-pass",
            role=User.ROLE_PARENT,
            first_name="Asha",
            last_name="Rao",
        )
        self.plan = SubscriptionPlan.objects.create(
            name="Contact plan",
            price="1000.00",
            duration_days=30,
            lead_access=True,
        )
        self.no_contact_plan = SubscriptionPlan.objects.create(
            name="Profile only",
            price="100.00",
            duration_days=30,
            lead_access=False,
        )
        self.school_client = APIClient()
        self.school_client.force_authenticate(user=self.school_admin)
        self.other_client = APIClient()
        self.other_client.force_authenticate(user=self.other_admin)
        self.super_client = APIClient()
        self.super_client.force_authenticate(user=self.superuser)
        self.parent_client = APIClient()
        self.parent_client.force_authenticate(user=self.parent)

    def _submit(self):
        return self.parent_client.post(
            "/api/admissions/enquiries/",
            {
                "school": str(self.school.school_id),
                "source": "SCHOOL_DETAIL",
                "parent_full_name": "Asha Rao",
                "parent_email": "secret-parent@private.test",
                "parent_phone": "919000111222",
                "message": "We would like to visit the campus.",
            },
            format="json",
        )

    def test_parent_submission_reaches_super_admin_and_school(self):
        with self.captureOnCommitCallbacks(execute=True):
            created = self._submit()
        self.assertEqual(created.status_code, 201, created.data)
        self.assertTrue(created.data["enquiry_code"])
        self.assertEqual(created.data["source"], "SCHOOL_DETAIL")

        school_rows = self.school_client.get("/api/dashboards/school/enquiries/")
        self.assertEqual(school_rows.status_code, 200, school_rows.data)
        self.assertEqual(school_rows.data["count"], 1)
        self.assertEqual(school_rows.data["results"][0]["parent_name"], "Asha Rao")
        self.assertIn("visit the campus", school_rows.data["results"][0]["message"])

        admin_rows = self.super_client.get("/api/dashboards/admin/enquiries/")
        self.assertEqual(admin_rows.status_code, 200, admin_rows.data)
        self.assertEqual(admin_rows.data["results"][0]["enquiry_code"], created.data["enquiry_code"])
        self.assertEqual(admin_rows.data["results"][0]["parent_email"], "secret-parent@private.test")
        self.assertEqual(admin_rows.data["results"][0]["school_name"], "Enquiry School")

    def test_school_without_entitlement_cannot_read_contact_fields(self):
        with self.captureOnCommitCallbacks(execute=True):
            created = self._submit()
        detail = self.school_client.get(f"/api/admissions/enquiries/{created.data['enquiry_id']}/")
        self.assertEqual(detail.data["guest_email"], "")
        self.assertEqual(detail.data["guest_phone"], "")
        self.assertEqual(detail.data["guest_full_name"], "Asha Rao")
        self.assertTrue(detail.data["contacts_locked"])
        self.assertNotIn("secret-parent@private.test", detail.content.decode())
        self.assertNotIn("919000111222", detail.content.decode())
        self.assertIn("no-store", detail["Cache-Control"])

        exported = self.school_client.get("/api/dashboards/school/enquiries/export/")
        self.assertNotIn("secret-parent@private.test", exported.data["csv"])
        self.assertNotIn("919000111222", exported.data["csv"])
        self.assertIn("Available with an eligible subscription", exported.data["csv"])

        searched = self.school_client.get("/api/admissions/enquiries/?search=919000111222")
        self.assertEqual(searched.data["results"], [])
        searched_by_name = self.school_client.get("/api/admissions/enquiries/?search=Asha")
        self.assertEqual(len(searched_by_name.data["results"]), 1)

    def test_school_email_omits_protected_contacts_and_parent_is_acknowledged(self):
        with self.captureOnCommitCallbacks(execute=True):
            created = self._submit()
        enquiry = AdmissionEnquiry.objects.get(enquiry_id=created.data["enquiry_id"])
        captured = []

        def capture(**kwargs):
            captured.append(kwargs)
            return None

        with override_settings(
            FRONTEND_URL="https://boardingedu.test",
            PUBLIC_BACKEND_URL="https://backend.boardingedu.test",
        ), patch("apps.notifications.services.queue_email", side_effect=capture):
            send_school_enquiry_notification(
                "office@enquiry-school.test",
                enquiry.school.school_name,
                enquiry.enquiry_code,
            )
            send_platform_enquiry_notification(
                "platform@enquiry.test",
                enquiry.school.school_name,
                enquiry.enquiry_code,
            )
            send_admission_enquiry_confirmation(
                "secret-parent@private.test",
                enquiry.school.school_name,
                enquiry.enquiry_code,
            )
        school_body = next(item["body"] for item in captured if item["audience"] == "SCHOOL")
        platform_body = next(item["body"] for item in captured if item["audience"] == "PLATFORM")
        parent_body = next(item["body"] for item in captured if item["audience"] == "PARENT")
        school_email = next(item for item in captured if item["audience"] == "SCHOOL")
        platform_email = next(item for item in captured if item["audience"] == "PLATFORM")
        parent_email = next(item for item in captured if item["audience"] == "PARENT")
        expected_admin_url = (
            "https://backend.boardingedu.test"
            + reverse("admin:admissions_admissionenquiry_change", args=[enquiry.pk])
        )
        expected_school_dashboard_url = (
            "https://boardingedu.test/dashboard/school/enquiries/"
        )
        self.assertNotIn("secret-parent@private.test", school_body)
        self.assertNotIn("919000111222", school_body)
        self.assertIn(enquiry.enquiry_code, school_body)
        self.assertIn("Asha Rao", school_body)
        self.assertIn("subscription", school_body.lower())
        self.assertIn("secret-parent@private.test", platform_body)
        self.assertIn("919000111222", platform_body)
        self.assertIn(enquiry.enquiry_code, parent_body)
        self.assertIn("Enquiry School", parent_body)
        self.assertNotIn("subscription", parent_body.lower())
        self.assertEqual(
            school_email["action_url"],
            expected_school_dashboard_url,
        )
        self.assertIn(expected_school_dashboard_url, school_email["body"])
        self.assertEqual(platform_email["action_url"], expected_admin_url)
        self.assertEqual(
            parent_email["action_url"],
            "https://boardingedu.test/dashboard/parent/",
        )

    def test_eligible_subscription_reveals_contacts_until_it_expires(self):
        with self.captureOnCommitCallbacks(execute=True):
            created = self._submit()
        now = timezone.now()
        subscription = SchoolSubscription.objects.create(
            school=self.school,
            plan=self.plan,
            status=SchoolSubscription.STATUS_ACTIVE,
            starts_at=now - timedelta(hours=1),
            expires_at=now + timedelta(days=10),
        )
        open_detail = self.school_client.get(f"/api/admissions/enquiries/{created.data['enquiry_id']}/")
        self.assertEqual(open_detail.data["guest_email"], "secret-parent@private.test")
        self.assertEqual(open_detail.data["guest_phone"], "919000111222")
        self.assertFalse(open_detail.data["contacts_locked"])
        self.assertTrue(
            EnquiryAccessEvent.objects.filter(
                actor=self.school_admin,
                action=EnquiryAccessEvent.ACTION_CONTACT,
            ).exists()
        )

        subscription.expires_at = now - timedelta(minutes=1)
        subscription.save(update_fields=["expires_at"])
        locked = self.school_client.get(f"/api/admissions/enquiries/{created.data['enquiry_id']}/")
        self.assertEqual(locked.data["guest_email"], "")
        self.assertEqual(locked.data["guest_phone"], "")
        self.assertNotIn("secret-parent@private.test", locked.content.decode())
        subscription.refresh_from_db()
        self.assertEqual(subscription.status, "EXPIRED")

    def test_active_plan_without_entitlement_pending_and_cancelled_stay_locked(self):
        with self.captureOnCommitCallbacks(execute=True):
            created = self._submit()
        now = timezone.now()
        subscription = SchoolSubscription.objects.create(
            school=self.school,
            plan=self.no_contact_plan,
            status=SchoolSubscription.STATUS_ACTIVE,
            starts_at=now - timedelta(hours=1),
            expires_at=now + timedelta(days=10),
        )
        locked = self.school_client.get(f"/api/admissions/enquiries/{created.data['enquiry_id']}/")
        self.assertEqual(locked.data["guest_email"], "")
        self.assertFalse(locked.data["contacts_locked"] is False)

        subscription.status = SchoolSubscription.STATUS_CANCELLED
        subscription.plan = self.plan
        subscription.save(update_fields=["status", "plan"])
        cancelled = self.school_client.get(f"/api/admissions/enquiries/{created.data['enquiry_id']}/")
        self.assertEqual(cancelled.data["guest_email"], "")

        subscription.status = SchoolSubscription.STATUS_PENDING
        subscription.save(update_fields=["status"])
        pending = self.school_client.get(f"/api/admissions/enquiries/{created.data['enquiry_id']}/")
        self.assertEqual(pending.data["guest_phone"], "")

    def test_school_admin_cannot_read_another_schools_enquiry(self):
        with self.captureOnCommitCallbacks(execute=True):
            created = self._submit()
        other = self.other_client.get(f"/api/admissions/enquiries/{created.data['enquiry_id']}/")
        self.assertEqual(other.status_code, 404)
        self.assertNotIn("secret-parent@private.test", other.content.decode())
        notes = self.other_client.post(
            f"/api/dashboards/school/enquiries/{created.data['enquiry_id']}/notes/",
            {"body": "Should not save"},
            format="json",
        )
        self.assertEqual(notes.status_code, 404)

    def test_failed_email_does_not_drop_the_enquiry(self):
        with self.captureOnCommitCallbacks(execute=True):
            created = self._submit()
        self.assertEqual(created.status_code, 201)
        enquiry = AdmissionEnquiry.objects.get(enquiry_code=created.data["enquiry_code"])
        self.assertGreaterEqual(enquiry.email_deliveries.count(), 1)
        self.assertTrue(enquiry.email_deliveries.filter(status=EmailDelivery.Status.FAILED).exists())

    def test_duplicate_school_notification_is_not_sent_twice(self):
        enquiry = AdmissionEnquiry.objects.create(
            school=self.school,
            academic_year=self.year,
            guest_full_name="Asha Rao",
            guest_email="secret-parent@private.test",
            guest_phone="919000111222",
            message="Hello",
            source="LISTING",
        )

        class Provider:
            def send(self, **kwargs):
                return "provider-id"

        with patch("apps.notifications.services.get_email_provider", return_value=Provider()):
            first = send_school_enquiry_notification("office@enquiry-school.test", "Enquiry School", enquiry.enquiry_code)
            second = send_school_enquiry_notification("office@enquiry-school.test", "Enquiry School", enquiry.enquiry_code)
        self.assertEqual(first.delivery_id, second.delivery_id)
        self.assertEqual(
            EmailDelivery.objects.filter(
                enquiry=enquiry,
                notification_type="school_admission_enquiry",
            ).count(),
            1,
        )

    def test_unauthorized_requests_cannot_retrieve_contacts(self):
        enquiry = AdmissionEnquiry.objects.create(
            school=self.school,
            academic_year=self.year,
            guest_full_name="Asha Rao",
            guest_email="secret-parent@private.test",
            guest_phone="919000111222",
            message="Hello",
        )
        anonymous = APIClient().get(f"/api/admissions/enquiries/{enquiry.enquiry_id}/")
        self.assertIn(anonymous.status_code, (401, 403))
        self.assertNotIn("secret-parent@private.test", anonymous.content.decode())
        blocked = self.school_client.get("/api/dashboards/admin/enquiries/")
        self.assertEqual(blocked.status_code, 403)
        directory = self.school_client.get("/api/users/parent-profiles/")
        self.assertNotIn("secret-parent@private.test", directory.content.decode())

    def test_provider_failure_is_recorded_and_enquiry_remains(self):
        enquiry = AdmissionEnquiry.objects.create(
            school=self.school,
            academic_year=self.year,
            guest_full_name="Asha Rao",
            guest_email="secret-parent@private.test",
            guest_phone="919000111222",
            message="Hello",
        )

        class Provider:
            def send(self, **kwargs):
                raise EmailDeliveryError("provider_temporary_error")

        with patch("apps.notifications.services.get_email_provider", return_value=Provider()):
            delivery = send_platform_enquiry_notification(
                "platform@enquiry.test",
                "Enquiry School",
                enquiry.enquiry_code,
            )
        enquiry.refresh_from_db()
        self.assertIsNotNone(enquiry.pk)
        self.assertEqual(delivery.status, EmailDelivery.Status.FAILED)
        self.assertEqual(delivery.error_code, "provider_temporary_error")
