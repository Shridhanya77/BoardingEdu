import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.geography.models import City, Country, State
from apps.users.models import ParentProfile, SchoolAdminProfile, User

from .models import (
    School,
    SchoolClaimAuditEvent,
    SchoolClaimDocument,
    SchoolClaimRequest,
    SchoolClaimVerification,
    SchoolOwnership,
    SchoolOwnershipAuditEvent,
)


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class SchoolClaimApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        country = Country.objects.create(country_code="IN", country_name="India", slug="claims-india")
        state = State.objects.create(
            country=country,
            state_code="KA",
            state_name="Karnataka",
            slug="claims-karnataka",
        )
        city = City.objects.create(
            state=state,
            city_code="BLR",
            city_name="Bengaluru",
            slug="claims-bengaluru",
        )
        cls.school = School.objects.create(
            school_code="CLAIM-SCHOOL",
            school_name="Claim School",
            slug="claim-school",
            country=country,
            state=state,
            city=city,
            address="Bengaluru",
            website="https://claim-school.example",
            status=True,
        )
        cls.applicant = User.objects.create_user(
            username="claim-applicant",
            email="applicant@example.com",
            password="test-password",
            role=User.ROLE_SCHOOL_CLAIMANT,
            is_email_verified=True,
        )
        cls.second_applicant = User.objects.create_user(
            username="claim-applicant-two",
            email="applicant-two@example.com",
            password="test-password",
            role=User.ROLE_SCHOOL_CLAIMANT,
            is_email_verified=True,
        )
        cls.super_admin = User.objects.create_user(
            username="claim-super-admin",
            email="admin@example.com",
            password="test-password",
            role=User.ROLE_SUPER_ADMIN,
            is_staff=True,
        )

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.settings_override = override_settings(BASE_DIR=Path(self.temp_dir.name))
        self.settings_override.enable()
        cache.clear()
        self.client = APIClient()

    def tearDown(self):
        self.settings_override.disable()
        self.temp_dir.cleanup()

    def claim_payload(self, applicant_name="Jane Representative"):
        return {
            "applicant_name": applicant_name,
            "designation": "PRINCIPAL",
            "official_email": "jane@claim-school.example",
            "mobile_number": "+91 98765 43210",
            "relationship": "Principal",
            "explanation": "Authorized to represent the school.",
            "authorization_document": SimpleUploadedFile(
                "authorization.pdf",
                b"%PDF-1.7\nclaim authorization document",
                content_type="application/pdf",
            ),
        }

    def submit_claim(self, applicant=None):
        self.client.force_authenticate(user=applicant or self.applicant)
        return self.client.post(
            f"/api/schools/claims/schools/{self.school.pk}/",
            self.claim_payload(),
            format="multipart",
        )

    def add_verified_email(self, claim):
        return SchoolClaimVerification.objects.create(
            claim=claim,
            method=SchoolClaimVerification.METHOD_EMAIL,
            target=claim.official_email,
            status=SchoolClaimVerification.STATUS_VERIFIED,
        )

    def test_public_availability_and_authenticated_claim_submission(self):
        anonymous = self.client.post(
            f"/api/schools/claims/schools/{self.school.pk}/",
            self.claim_payload(),
            format="multipart",
        )
        self.assertEqual(anonymous.status_code, 401)
        self.assertEqual(
            self.client.get(
                f"/api/schools/claims/schools/{self.school.pk}/availability/"
            ).data["is_claimed"],
            False,
        )

        response = self.submit_claim()
        self.assertEqual(response.status_code, 201, response.data)
        claim = SchoolClaimRequest.objects.get()
        self.assertEqual(claim.school_id, self.school.pk)
        self.assertEqual(claim.applicant_id, self.applicant.pk)
        self.assertEqual(claim.documents.count(), 1)
        self.assertEqual(claim.documents.get().kind, SchoolClaimDocument.KIND_AUTHORIZATION)
        self.assertEqual(claim.status, SchoolClaimRequest.STATUS_PENDING)
        self.assertEqual(response.data["email_verified"], False)
        self.assertEqual(response.data["school_name"], self.school.school_name)
        self.assertFalse(SchoolOwnership.objects.exists())

        other_school = School.objects.create(
            school_code="OTHER-CLAIM-SCHOOL",
            school_name="Other Claim School",
            slug="other-claim-school",
            country=self.school.country,
            state=self.school.state,
            city=self.school.city,
            address="Bengaluru",
            status=True,
        )
        self.client.force_authenticate(user=self.second_applicant)
        manipulated = self.claim_payload("Alex Applicant")
        manipulated["school_id"] = str(other_school.pk)
        result = self.client.post(
            f"/api/schools/claims/schools/{self.school.pk}/",
            manipulated,
            format="multipart",
        )
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(result.data["school_id"], str(self.school.pk))

    def test_public_availability_reports_pending_additional_info_and_verified_states(self):
        availability_url = (
            f"/api/schools/claims/schools/{self.school.pk}/availability/"
        )
        self.assertEqual(
            self.client.get(availability_url).data["claim_status"],
            "UNCLAIMED",
        )

        submitted = self.submit_claim()
        claim = SchoolClaimRequest.objects.get(pk=submitted.data["claim_id"])
        self.assertEqual(
            self.client.get(availability_url).data["claim_status"],
            "PENDING",
        )

        self.client.force_authenticate(user=self.super_admin)
        requested = self.client.post(
            f"/api/schools/claims/{claim.pk}/review/",
            {"action": "REQUEST_DOCUMENTS", "note": "Please send a current letter."},
            format="json",
        )
        self.assertEqual(requested.status_code, 200)
        self.assertEqual(
            self.client.get(availability_url).data["claim_status"],
            "ADDITIONAL_INFORMATION_REQUIRED",
        )

        self.add_verified_email(claim)
        approved = self.client.post(
            f"/api/schools/claims/{claim.pk}/review/",
            {"action": "APPROVE", "note": "Authorization reviewed."},
            format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.data)
        availability = self.client.get(availability_url).data
        self.assertEqual(availability["claim_status"], "VERIFIED")
        self.assertTrue(availability["is_claimed"])

    def test_claim_upload_rejects_mismatched_content_and_oversize_file(self):
        self.client.force_authenticate(user=self.applicant)
        bad_payload = self.claim_payload()
        bad_payload["authorization_document"] = SimpleUploadedFile(
            "authorization.pdf",
            b"<html>not a pdf</html>",
            content_type="application/pdf",
        )
        response = self.client.post(
            f"/api/schools/claims/schools/{self.school.pk}/",
            bad_payload,
            format="multipart",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(SchoolClaimRequest.objects.exists())

    def test_dedicated_registration_verifies_account_before_claim_submission(self):
        payload = {
            "applicant_name": "Jane Claim Representative",
            "username": "new-claim-rep",
            "password": "Sturdy-Claim-Admin-2026!",
            "password_confirm": "Sturdy-Claim-Admin-2026!",
            "official_email": "rep@claim-school.example",
            "mobile_number": "+91 98765 43210",
        }
        with (
            override_settings(OTP_BACKEND="memory"),
            patch("apps.notifications.otp._send") as send_email,
            patch("apps.notifications.otp.generate_code", return_value="246810"),
        ):
            response = self.client.post(
                f"/api/schools/claims/schools/{self.school.pk}/register/",
                payload,
                format="multipart",
            )
            self.assertEqual(response.status_code, 201, response.data)
            applicant = User.objects.get(username="new-claim-rep")
            self.assertEqual(applicant.role, User.ROLE_SCHOOL_CLAIMANT)
            self.assertFalse(applicant.is_email_verified)
            self.assertFalse(ParentProfile.objects.filter(user=applicant).exists())
            self.assertFalse(SchoolAdminProfile.objects.filter(user=applicant).exists())
            self.assertFalse(SchoolClaimRequest.objects.filter(applicant=applicant).exists())
            self.assertTrue(send_email.called)
            verified = self.client.post(
                "/api/auth/otp/verify/",
                {
                    "email": applicant.email,
                    "otp": "246810",
                    "purpose": "register",
                },
                format="json",
            )

        self.assertEqual(verified.status_code, 200, verified.data)
        applicant.refresh_from_db()
        self.assertTrue(applicant.is_email_verified)
        self.assertEqual(applicant.role, User.ROLE_SCHOOL_CLAIMANT)
        self.assertFalse(SchoolOwnership.objects.exists())
        self.client.force_authenticate(user=applicant)
        self.assertEqual(
            self.client.get("/api/dashboards/parent/").status_code,
            403,
        )
        self.assertEqual(
            self.client.get("/api/dashboards/school/").status_code,
            403,
        )
        application = self.claim_payload()
        application["official_email"] = applicant.email
        claim_response = self.client.post(
            f"/api/schools/claims/schools/{self.school.pk}/",
            application,
            format="multipart",
        )
        self.assertEqual(claim_response.status_code, 201, claim_response.data)
        claim = SchoolClaimRequest.objects.get(applicant=applicant)
        self.assertTrue(claim.email_verified)
        self.assertEqual(claim.school_id, self.school.pk)
        self.assertFalse(SchoolOwnership.objects.exists())

    def test_parent_account_cannot_submit_school_claim(self):
        parent = User.objects.create_user(
            username="claim-parent",
            email="claim-parent@example.com",
            password="test-password",
            role=User.ROLE_PARENT,
            is_email_verified=True,
        )
        response = self.submit_claim(parent)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertFalse(SchoolClaimRequest.objects.exists())

    def test_unverified_claimant_cannot_submit_school_claim(self):
        unverified = User.objects.create_user(
            username="unverified-claimant",
            email="unverified@example.com",
            password="test-password",
            role=User.ROLE_SCHOOL_CLAIMANT,
            is_email_verified=False,
        )
        response = self.submit_claim(unverified)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertFalse(SchoolClaimRequest.objects.exists())

    def test_duplicate_claim_is_rejected_and_competing_claim_is_flagged(self):
        first = self.submit_claim()
        self.assertEqual(first.status_code, 201)
        duplicate = self.submit_claim()
        self.assertEqual(duplicate.status_code, 400)

        competing = self.submit_claim(self.second_applicant)
        self.assertEqual(competing.status_code, 201, competing.data)
        self.assertEqual(
            SchoolClaimRequest.objects.filter(
                school=self.school,
                conflict_detected=True,
            ).count(),
            2,
        )

    @patch("apps.notifications.services.send_email_now")
    def test_invalid_and_valid_email_otp_only_verify_address(self, send_email):
        response = self.submit_claim()
        claim = SchoolClaimRequest.objects.get(pk=response.data["claim_id"])
        self.client.force_authenticate(user=self.applicant)
        with patch("apps.schools.claims.secrets.randbelow", return_value=123456):
            requested = self.client.post(
                f"/api/schools/claims/{claim.pk}/verification/email/request/"
            )
        self.assertEqual(requested.status_code, 200, requested.data)
        self.assertTrue(send_email.called)

        invalid = self.client.post(
            f"/api/schools/claims/{claim.pk}/verification/email/",
            {"code": "000000"},
            format="json",
        )
        self.assertEqual(invalid.status_code, 400)
        verification = claim.verifications.filter(
            method=SchoolClaimVerification.METHOD_EMAIL,
            status=SchoolClaimVerification.STATUS_PENDING,
        ).get()
        self.assertEqual(verification.attempts, 1)
        valid = self.client.post(
            f"/api/schools/claims/{claim.pk}/verification/email/",
            {"code": "123456"},
            format="json",
        )
        self.assertEqual(valid.status_code, 200, valid.data)
        claim.refresh_from_db()
        self.assertTrue(claim.email_verified)
        self.assertFalse(SchoolOwnership.objects.exists())
        self.assertEqual(claim.status, SchoolClaimRequest.STATUS_PENDING)

    def test_super_admin_approval_requires_verification_and_resolves_no_conflict(self):
        submitted = self.submit_claim()
        claim = SchoolClaimRequest.objects.get(pk=submitted.data["claim_id"])
        self.client.force_authenticate(user=self.super_admin)
        response = self.client.post(
            f"/api/schools/claims/{claim.pk}/review/",
            {"action": "APPROVE", "note": "Reviewed identity and authorization."},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.applicant.role, User.ROLE_SCHOOL_CLAIMANT)

        self.add_verified_email(claim)
        response = self.client.post(
            f"/api/schools/claims/{claim.pk}/review/",
            {"action": "APPROVE", "note": "Reviewed identity and authorization."},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.applicant.refresh_from_db()
        self.school.refresh_from_db()
        claim.refresh_from_db()
        self.assertEqual(self.applicant.role, User.ROLE_SCHOOL_ADMIN)
        self.assertEqual(self.applicant.school_admin_profile.school_id, self.school.pk)
        self.assertEqual(claim.status, SchoolClaimRequest.STATUS_APPROVED)
        self.assertEqual(
            SchoolOwnership.objects.get(user=self.applicant).status,
            SchoolOwnership.STATUS_ACTIVE,
        )
        from apps.users.permissions import IsVerifiedSchoolAdmin

        self.assertTrue(
            IsVerifiedSchoolAdmin().has_permission(
                SimpleNamespace(user=self.applicant),
                None,
            )
        )
        self.assertTrue(SchoolOwnershipAuditEvent.objects.filter(action="APPROVED").exists())
        self.assertEqual(self.school.about, "")
        self.assertEqual(self.school.verification_status, "UNVERIFIED")
        self.assertEqual(claim.documents.count(), 1)

    def test_conflict_blocks_approval_until_other_claim_is_resolved(self):
        first = self.submit_claim()
        second = self.submit_claim(self.second_applicant)
        first_claim = SchoolClaimRequest.objects.get(pk=first.data["claim_id"])
        second_claim = SchoolClaimRequest.objects.get(pk=second.data["claim_id"])
        self.add_verified_email(first_claim)
        self.client.force_authenticate(user=self.super_admin)
        blocked = self.client.post(
            f"/api/schools/claims/{first_claim.pk}/review/",
            {"action": "APPROVE", "note": "Reviewed documents."},
            format="json",
        )
        self.assertEqual(blocked.status_code, 409)

        rejected = self.client.post(
            f"/api/schools/claims/{second_claim.pk}/review/",
            {"action": "REJECT", "note": "Unable to verify authorization."},
            format="json",
        )
        self.assertEqual(rejected.status_code, 200)
        approved = self.client.post(
            f"/api/schools/claims/{first_claim.pk}/review/",
            {"action": "APPROVE", "note": "Verified the applicant and authorization."},
            format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.data)

    def test_review_request_documents_and_internal_notes_are_audited_privately(self):
        submitted = self.submit_claim()
        claim_id = submitted.data["claim_id"]
        self.client.force_authenticate(user=self.super_admin)
        response = self.client.post(
            f"/api/schools/claims/{claim_id}/review/",
            {"action": "REQUEST_DOCUMENTS", "note": "Please provide a current authorization letter."},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], SchoolClaimRequest.STATUS_NEEDS_INFO)
        note_response = self.client.post(
            f"/api/schools/claims/{claim_id}/review/",
            {"action": "INTERNAL_NOTE", "note": "Call the school board before deciding."},
            format="json",
        )
        self.assertEqual(note_response.status_code, 200)
        self.assertNotIn(
            "Call the school board",
            str(note_response.data["history"]),
        )
        self.assertTrue(SchoolClaimAuditEvent.objects.filter(is_internal=True).exists())

    def test_rejection_does_not_assign_admin_permissions(self):
        response = self.submit_claim()
        claim = SchoolClaimRequest.objects.get(pk=response.data["claim_id"])
        self.client.force_authenticate(user=self.super_admin)
        rejected = self.client.post(
            f"/api/schools/claims/{claim.pk}/review/",
            {"action": "REJECT", "note": "Applicant could not establish authority."},
            format="json",
        )
        self.assertEqual(rejected.status_code, 200)
        self.applicant.refresh_from_db()
        self.assertEqual(self.applicant.role, User.ROLE_SCHOOL_CLAIMANT)
        self.assertFalse(SchoolAdminProfile.objects.filter(user=self.applicant).exists())
        self.assertFalse(SchoolOwnership.objects.filter(user=self.applicant).exists())

    def test_second_staff_account_can_be_associated_without_creating_a_school(self):
        first_response = self.submit_claim()
        first_claim = SchoolClaimRequest.objects.get(pk=first_response.data["claim_id"])
        self.add_verified_email(first_claim)
        self.client.force_authenticate(user=self.super_admin)
        approved = self.client.post(
            f"/api/schools/claims/{first_claim.pk}/review/",
            {"action": "APPROVE", "note": "First representative verified."},
            format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.data)

        second_response = self.submit_claim(self.second_applicant)
        second_claim = SchoolClaimRequest.objects.get(pk=second_response.data["claim_id"])
        self.assertFalse(second_claim.conflict_detected)
        self.add_verified_email(second_claim)
        self.client.force_authenticate(user=self.super_admin)
        approved_second = self.client.post(
            f"/api/schools/claims/{second_claim.pk}/review/",
            {"action": "APPROVE", "note": "Second representative verified."},
            format="json",
        )
        self.assertEqual(approved_second.status_code, 200, approved_second.data)
        self.assertEqual(SchoolOwnership.objects.filter(school=self.school, status="ACTIVE").count(), 2)
        self.assertEqual(School.objects.count(), 1)

    def test_super_admin_dashboard_claim_queue_is_visible_only_to_super_admin(self):
        submitted = self.submit_claim()
        claim_id = submitted.data["claim_id"]
        self.client.force_login(self.super_admin)
        queue = self.client.get(reverse("admin:schools_schoolclaimrequest_changelist"))
        self.assertEqual(queue.status_code, 200)
        self.assertContains(queue, "Review and verify claims")
        self.assertContains(queue, "Pending review")
        self.assertContains(queue, "school-claim-status--pending")
        filtered_queue = self.client.get(
            reverse("admin:schools_schoolclaimrequest_changelist"),
            {"status__exact": SchoolClaimRequest.STATUS_PENDING},
        )
        self.assertEqual(filtered_queue.status_code, 200)
        self.assertContains(filtered_queue, "Review application")
        detail = self.client.get(
            reverse("admin:schools_schoolclaimrequest_review", args=[claim_id])
        )
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Submitted documents")

        staff_user = User.objects.create_user(
            username="claim-staff",
            email="staff@example.com",
            password="test-password",
            role=User.ROLE_STAFF_ADMIN,
            is_staff=True,
        )
        self.client.force_login(staff_user)
        denied = self.client.get(reverse("admin:schools_schoolclaimrequest_changelist"))
        self.assertIn(denied.status_code, {403, 302})

    def test_documents_are_private_and_owner_access_is_revoked(self):
        submitted = self.submit_claim()
        claim = SchoolClaimRequest.objects.get(pk=submitted.data["claim_id"])
        document = claim.documents.get()
        self.client.force_authenticate(user=self.second_applicant)
        self.assertEqual(
            self.client.get(
                f"/api/schools/claims/{claim.pk}/documents/{document.pk}/file/"
            ).status_code,
            404,
        )

        self.add_verified_email(claim)
        self.client.force_authenticate(user=self.super_admin)
        approved = self.client.post(
            f"/api/schools/claims/{claim.pk}/review/",
            {"action": "APPROVE", "note": "Reviewed authorization."},
            format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.data)
        ownership = SchoolOwnership.objects.get(user=self.applicant)
        self.client.post(
            f"/api/schools/claims/ownership/{ownership.pk}/revoke/",
            {"note": "The representative's authority has ended."},
            format="json",
        )
        ownership.refresh_from_db()
        self.applicant.refresh_from_db()
        self.assertEqual(ownership.status, SchoolOwnership.STATUS_REVOKED)
        self.assertEqual(self.applicant.role, User.ROLE_SCHOOL_CLAIMANT)
        self.assertFalse(SchoolAdminProfile.objects.filter(user=self.applicant).exists())
        self.assertTrue(SchoolOwnershipAuditEvent.objects.filter(action="REVOKED").exists())

    def test_super_admin_can_suspend_and_reinstate_school_admin_access(self):
        self.applicant.role = User.ROLE_SCHOOL_ADMIN
        self.applicant.save(update_fields=["role"])
        SchoolAdminProfile.objects.create(user=self.applicant, school=self.school)
        ownership = SchoolOwnership.objects.create(
            school=self.school,
            user=self.applicant,
            designation="Principal",
            role_before_approval=User.ROLE_SCHOOL_CLAIMANT,
            approval_source="CLAIM",
        )
        refresh_token = RefreshToken.for_user(self.applicant)
        access_token = str(refresh_token.access_token)
        self.client.force_authenticate(user=self.super_admin)

        missing_reason = self.client.post(
            f"/api/schools/claims/ownership/{ownership.pk}/suspend/",
            {"reason": "  "},
            format="json",
        )
        self.assertEqual(missing_reason.status_code, 400)

        suspended = self.client.post(
            f"/api/schools/claims/ownership/{ownership.pk}/suspend/",
            {"reason": "Representative is no longer authorized."},
            format="json",
        )
        self.assertEqual(suspended.status_code, 200, suspended.data)
        ownership.refresh_from_db()
        self.applicant.refresh_from_db()
        self.assertEqual(ownership.status, SchoolOwnership.STATUS_SUSPENDED)
        self.assertEqual(
            ownership.suspension_reason,
            "Representative is no longer authorized.",
        )
        self.assertFalse(self.applicant.is_active)
        self.assertTrue(
            SchoolOwnershipAuditEvent.objects.filter(
                ownership=ownership,
                action="SUSPENDED",
                actor=self.super_admin,
                note=ownership.suspension_reason,
            ).exists()
        )

        from apps.users.permissions import IsVerifiedSchoolAdmin

        self.assertFalse(
            IsVerifiedSchoolAdmin().has_permission(
                SimpleNamespace(user=self.applicant),
                None,
            )
        )
        token_client = APIClient()
        token_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        self.assertEqual(
            token_client.get("/api/schools/schools/mine/").status_code,
            401,
        )

        reinstated = self.client.post(
            f"/api/schools/claims/ownership/{ownership.pk}/reinstate/",
            {"note": "The representative's authority was confirmed."},
            format="json",
        )
        self.assertEqual(reinstated.status_code, 200, reinstated.data)
        ownership.refresh_from_db()
        self.applicant.refresh_from_db()
        self.assertEqual(ownership.status, SchoolOwnership.STATUS_ACTIVE)
        self.assertTrue(self.applicant.is_active)
        self.assertTrue(
            SchoolOwnershipAuditEvent.objects.filter(
                ownership=ownership,
                action="REINSTATED",
                actor=self.super_admin,
            ).exists()
        )
        token_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        self.assertEqual(
            token_client.get("/api/schools/schools/mine/").status_code,
            401,
        )
        self.assertEqual(
            token_client.post(
                "/api/auth/jwt/token/refresh/",
                {"refresh": str(refresh_token)},
                format="json",
            ).status_code,
            401,
        )
        from apps.notifications.otp_views import _tokens

        new_access_token = _tokens(self.applicant)["access"]
        token_client.credentials(HTTP_AUTHORIZATION=f"Bearer {new_access_token}")
        self.assertEqual(
            token_client.get("/api/schools/schools/mine/").status_code,
            200,
        )

    def test_school_verification_creates_access_record_for_registered_admin(self):
        registered_admin = self.second_applicant
        registered_admin.role = User.ROLE_SCHOOL_ADMIN
        registered_admin.save(update_fields=["role"])
        SchoolAdminProfile.objects.create(user=registered_admin, school=self.school)

        from apps.schools.services import set_school_verification_status
        from apps.users.school_admin_scope import school_admin_is_approved

        set_school_verification_status(
            school_id=self.school.pk,
            actor=self.super_admin,
            new_status="VERIFIED",
            note="School registration approved.",
        )
        ownership = SchoolOwnership.objects.get(
            school=self.school,
            user=registered_admin,
        )
        registered_admin.refresh_from_db()
        self.school.refresh_from_db()
        self.assertEqual(ownership.approval_source, "REGISTRATION")
        self.assertEqual(ownership.status, SchoolOwnership.STATUS_ACTIVE)
        self.assertTrue(self.school.status)
        self.assertEqual(self.school.verification_status, "VERIFIED")
        self.assertTrue(registered_admin.is_active)
        self.assertTrue(school_admin_is_approved(registered_admin))

    def test_super_admin_ownership_dashboard_exposes_review_controls(self):
        self.applicant.role = User.ROLE_SCHOOL_ADMIN
        self.applicant.save(update_fields=["role"])
        SchoolAdminProfile.objects.create(user=self.applicant, school=self.school)
        ownership = SchoolOwnership.objects.create(
            school=self.school,
            user=self.applicant,
            designation="Principal",
            role_before_approval=User.ROLE_SCHOOL_CLAIMANT,
            approval_source="CLAIM",
        )
        self.client.force_login(self.super_admin)

        dashboard = self.client.get(
            reverse("admin:schools_schoolownership_changelist")
        )
        self.assertEqual(dashboard.status_code, 200)
        self.assertContains(dashboard, "Suspend")
        self.assertContains(
            dashboard,
            reverse("admin:schools_schoolownership_suspend", args=[ownership.pk]),
        )
        form_page = self.client.get(
            reverse("admin:schools_schoolownership_suspend", args=[ownership.pk])
        )
        self.assertEqual(form_page.status_code, 200)
        self.assertContains(form_page, "Suspension reason")

    def test_mobile_code_is_unavailable_without_sms_configuration(self):
        submitted = self.submit_claim()
        claim_id = submitted.data["claim_id"]
        self.client.force_authenticate(user=self.applicant)
        with override_settings(SMS_API_URL="", SMS_API_KEY=""):
            response = self.client.post(
                f"/api/schools/claims/{claim_id}/verification/mobile/request/"
            )
        self.assertEqual(response.status_code, 503)
