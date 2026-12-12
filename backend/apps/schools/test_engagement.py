from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import Mock

from django.contrib import admin
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory
from django.core.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.geography.models import City, Country, State
from apps.reviews.models import Review
from apps.users.models import ParentProfile, User
from .engagement import (
    correct_historical_view_baseline,
    recalculate_school_popularity,
    record_promotional_reach,
)
from .models import (
    Board,
    FeaturedPromotion,
    FeaturedPromotionHistory,
    FeaturedPromotionReachIdentity,
    School,
    SchoolCountDisplayAudit,
    SchoolType,
    SchoolEngagement,
    SchoolPopularity,
    SchoolPopularityConfig,
    SchoolViewCountBaseline,
    SchoolViewCountAudit,
)
from .admin import FeaturedPromotionAdmin, SchoolAdmin, SchoolAdminForm
from .tasks import deactivate_expired_promotions


class SchoolEngagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        country = Country.objects.create(
            country_code="IN",
            country_name="India",
            slug="engagement-india",
        )
        state = State.objects.create(
            country=country,
            state_code="KA",
            state_name="Karnataka",
            slug="engagement-karnataka",
        )
        city = City.objects.create(
            state=state,
            city_code="BLR",
            city_name="Bengaluru",
            slug="engagement-bengaluru",
        )
        cls.school_a = School.objects.create(
            school_code="ENGAGEMENT-A",
            school_name="Engagement School A",
            slug="engagement-school-a",
            country=country,
            state=state,
            city=city,
            address="Bengaluru",
            status=True,
            verification_status="VERIFIED",
        )
        cls.school_b = School.objects.create(
            school_code="ENGAGEMENT-B",
            school_name="Engagement School B",
            slug="engagement-school-b",
            country=country,
            state=state,
            city=city,
            address="Bengaluru",
            status=True,
            verification_status="VERIFIED",
        )

    def test_public_events_dedupe_per_visitor_school_event_and_day(self):
        client = APIClient()
        payload = {
            "school_id": str(self.school_a.school_id),
            "event_type": SchoolEngagement.EVENT_SCHOOL_VIEW,
        }

        first = client.post("/api/schools/engagement/", payload, format="json")
        self.assertEqual(first.status_code, 200)
        self.assertTrue(first.data["recorded"])
        visitor_token = first.cookies["be_visitor"].value

        repeated = client.post(
            "/api/schools/engagement/",
            payload,
            format="json",
            HTTP_COOKIE=f"be_visitor={visitor_token}",
        )
        self.assertEqual(repeated.status_code, 200)
        self.assertFalse(repeated.data["recorded"])
        self.assertEqual(
            SchoolEngagement.objects.filter(
                school=self.school_a,
                event_type=SchoolEngagement.EVENT_SCHOOL_VIEW,
            ).count(),
            1,
        )

        another_visitor = APIClient().post(
            "/api/schools/engagement/",
            payload,
            format="json",
        )
        self.assertEqual(another_visitor.status_code, 200)
        self.assertTrue(another_visitor.data["recorded"])
        self.assertEqual(
            SchoolEngagement.objects.filter(
                school=self.school_a,
                event_type=SchoolEngagement.EVENT_SCHOOL_VIEW,
            ).count(),
            2,
        )
        admin_user = User.objects.create_user(
            username="view-count-refresh-admin",
            password="secret",
            role=User.ROLE_SUPER_ADMIN,
        )
        admin_client = APIClient()
        admin_client.force_authenticate(admin_user)
        management = admin_client.get("/api/schools/engagement/management/")
        self.assertEqual(management.status_code, 200)
        school_stats = next(
            row
            for row in management.data["results"]
            if row["school_id"] == self.school_a.pk
        )
        self.assertEqual(school_stats["actual_view_count"], 2)

    def test_view_baseline_correction_is_documented_and_audited(self):
        admin_user = User.objects.create_user(
            username="view-count-admin",
            password="secret",
            role=User.ROLE_SUPER_ADMIN,
        )
        self._create_event(
            self.school_a,
            SchoolEngagement.EVENT_SCHOOL_VIEW,
            "tracked-viewer",
            timezone.now(),
        )

        with self.assertRaisesMessage(ValueError, "Supporting documentation is required."):
            correct_historical_view_baseline(
                self.school_a,
                75,
                "Migration reconciliation",
                "",
                admin_user,
            )
        audit = correct_historical_view_baseline(
            self.school_a,
            75,
            "Migration reconciliation",
            "Legacy analytics export, ticket ENG-12.",
            admin_user,
        )

        self.assertEqual(audit.previous_baseline, 0)
        self.assertEqual(audit.corrected_baseline, 75)
        self.assertEqual(audit.previous_total, 1)
        self.assertEqual(audit.corrected_total, 76)
        self.assertEqual(audit.administrator, admin_user)
        self.assertEqual(SchoolViewCountAudit.objects.count(), 1)

    def test_view_count_audit_page_shows_new_views_and_refreshes(self):
        admin_user = User.objects.create_user(
            username="live-view-audit-admin",
            password="secret",
            role=User.ROLE_SUPER_ADMIN,
            is_staff=True,
        )
        first_view = APIClient().post(
            "/api/schools/engagement/",
            {
                "school_id": str(self.school_a.school_id),
                "event_type": SchoolEngagement.EVENT_SCHOOL_VIEW,
            },
            format="json",
        )
        self.assertEqual(first_view.status_code, 200)
        self.assertTrue(first_view.data["recorded"])
        self.client.force_login(admin_user)

        audit_url = reverse("admin:schools_schoolviewcountaudit_changelist")
        first_response = self.client.get(audit_url)
        self.assertEqual(first_response.status_code, 200)
        self.assertContains(first_response, "Live school view audit")
        self.assertContains(first_response, "Engagement School A")
        self.assertContains(first_response, "Actual views including baseline")
        self.assertContains(first_response, "Accepted views")
        self.assertContains(first_response, "History (1)")
        self.assertContains(first_response, "refreshes automatically every 10 seconds")
        self.assertContains(first_response, "Historical baseline corrections")
        self.assertEqual(first_response.content.decode().count("Engagement School A"), 1)

        second_view = APIClient().post(
            "/api/schools/engagement/",
            {
                "school_id": str(self.school_a.school_id),
                "event_type": SchoolEngagement.EVENT_SCHOOL_VIEW,
            },
            format="json",
        )
        self.assertEqual(second_view.status_code, 200)
        self.assertTrue(second_view.data["recorded"])
        updated_response = self.client.get(audit_url)
        self.assertContains(updated_response, "Engagement School A")
        self.assertEqual(updated_response.content.decode().count("Engagement School A"), 1)
        self.assertContains(updated_response, "History (2)")

        history_response = self.client.get(
            audit_url,
            {"school": str(self.school_a.school_id)},
        )
        self.assertEqual(history_response.status_code, 200)
        self.assertContains(history_response, "View history: Engagement School A")
        self.assertContains(history_response, "Accepted unique views")
        self.assertContains(history_response, "2</strong>")
        self.assertContains(history_response, "Visitor view recorded at")
        self.assertEqual(
            self.client.get(audit_url, {"school": "not-a-school-id"}).status_code,
            404,
        )

    def test_baseline_admin_bulk_updates_multiple_schools_with_audit(self):
        admin_user = User.objects.create_user(
            username="bulk-view-count-admin",
            password="secret",
            role=User.ROLE_SUPER_ADMIN,
            is_staff=True,
        )
        self.client.force_login(admin_user)

        response = self.client.post(
            reverse("admin:schools_schoolviewcountbaseline_bulk_update"),
            {
                "source_rows": "school_code,baseline_count\nENGAGEMENT-A,75\nENGAGEMENT-B,120",
                "correction_reason": "Importing verified opening counts",
                "documentation": "Reviewed legacy analytics export.",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            SchoolViewCountBaseline.objects.get(school=self.school_a).baseline_count,
            75,
        )
        self.assertEqual(
            SchoolViewCountBaseline.objects.get(school=self.school_b).baseline_count,
            120,
        )
        self.assertEqual(
            SchoolViewCountAudit.objects.filter(administrator=admin_user).count(),
            2,
        )

    def test_baseline_admin_bulk_page_renders_school_filters_and_count_modes(self):
        admin_user = User.objects.create_user(
            username="view-count-page-admin",
            password="secret",
            role=User.ROLE_SUPER_ADMIN,
            is_staff=True,
        )
        self.client.force_login(admin_user)

        response = self.client.get(
            reverse("admin:schools_schoolviewcountbaseline_bulk_update"),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Category / school type")
        self.assertContains(response, "Select all schools matching the filters")
        self.assertContains(response, "Use one baseline count for all selected schools")
        self.assertContains(response, "Enter a separate baseline count for each school")
        self.assertContains(response, "Or import individual counts from CSV")

    def test_baseline_admin_bulk_rejects_unknown_schools_without_partial_updates(self):
        admin_user = User.objects.create_user(
            username="bulk-view-count-invalid-admin",
            password="secret",
            role=User.ROLE_SUPER_ADMIN,
            is_staff=True,
        )
        self.client.force_login(admin_user)

        response = self.client.post(
            reverse("admin:schools_schoolviewcountbaseline_bulk_update"),
            {
                "source_rows": "ENGAGEMENT-A,75\nUNKNOWN-SCHOOL,120",
                "correction_reason": "Importing verified opening counts",
                "documentation": "Reviewed legacy analytics export.",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Unknown school code")
        self.assertFalse(SchoolViewCountBaseline.objects.filter(school=self.school_a).exists())
        self.assertEqual(SchoolViewCountAudit.objects.count(), 0)

    def test_baseline_admin_shared_count_uses_all_selected_filters(self):
        admin_user = User.objects.create_user(
            username="filtered-view-count-admin",
            password="secret",
            role=User.ROLE_SUPER_ADMIN,
            is_staff=True,
        )
        self.client.force_login(admin_user)
        school_type, _ = SchoolType.objects.get_or_create(
            type_code="DAY",
            defaults={"type_name": "Day", "slug": "engagement-day"},
        )
        board, _ = Board.objects.get_or_create(
            board_code="CBSE",
            defaults={"board_name": "CBSE", "slug": "engagement-cbse"},
        )
        self.school_a.school_types.add(school_type)
        self.school_a.boards.add(board)

        response = self.client.post(
            reverse("admin:schools_schoolviewcountbaseline_bulk_update"),
            {
                "input_mode": "selection",
                "school_type": str(school_type.pk),
                "board": str(board.pk),
                "state": str(self.school_a.state_id),
                "city": str(self.school_a.city_id),
                "gender": self.school_a.gender,
                "selected_school_ids": [str(self.school_a.pk)],
                "count_mode": "shared",
                "shared_baseline_count": "75",
                "correction_reason": "Importing verified opening counts",
                "documentation": "Reviewed legacy analytics export.",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            SchoolViewCountBaseline.objects.get(school=self.school_a).baseline_count,
            75,
        )
        self.assertFalse(
            SchoolViewCountBaseline.objects.filter(school=self.school_b).exists()
        )
        self.assertEqual(SchoolViewCountAudit.objects.count(), 1)

    def test_baseline_admin_select_all_applies_shared_count_to_all_schools(self):
        admin_user = User.objects.create_user(
            username="all-view-count-admin",
            password="secret",
            role=User.ROLE_SUPER_ADMIN,
            is_staff=True,
        )
        self.client.force_login(admin_user)

        response = self.client.post(
            reverse("admin:schools_schoolviewcountbaseline_bulk_update"),
            {
                "input_mode": "selection",
                "select_all_filtered": "on",
                "count_mode": "shared",
                "shared_baseline_count": "35",
                "correction_reason": "Importing verified opening counts",
                "documentation": "Reviewed legacy analytics export.",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            SchoolViewCountBaseline.objects.get(school=self.school_a).baseline_count,
            35,
        )
        self.assertEqual(
            SchoolViewCountBaseline.objects.get(school=self.school_b).baseline_count,
            35,
        )
        self.assertEqual(SchoolViewCountAudit.objects.count(), 2)

    def test_baseline_admin_accepts_individual_counts_for_selected_schools(self):
        admin_user = User.objects.create_user(
            username="individual-view-count-admin",
            password="secret",
            role=User.ROLE_SUPER_ADMIN,
            is_staff=True,
        )
        self.client.force_login(admin_user)

        response = self.client.post(
            reverse("admin:schools_schoolviewcountbaseline_bulk_update"),
            {
                "input_mode": "selection",
                "selected_school_ids": [
                    str(self.school_a.pk),
                    str(self.school_b.pk),
                ],
                "count_mode": "individual",
                f"baseline_count_{self.school_a.pk}": "12",
                f"baseline_count_{self.school_b.pk}": "84",
                "correction_reason": "Importing verified opening counts",
                "documentation": "Reviewed legacy analytics export.",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            SchoolViewCountBaseline.objects.get(school=self.school_a).baseline_count,
            12,
        )
        self.assertEqual(
            SchoolViewCountBaseline.objects.get(school=self.school_b).baseline_count,
            84,
        )
        self.assertEqual(SchoolViewCountAudit.objects.count(), 2)

    def test_admin_managed_counts_are_audited_and_actual_records_remain_independent(self):
        admin_user = User.objects.create_user(
            username="count-display-admin",
            password="secret",
            role=User.ROLE_SUPER_ADMIN,
            is_staff=True,
        )
        review = Review.objects.create(
            school=self.school_a,
            rating=5,
            status=Review.STATUS_APPROVED,
            is_verified=True,
        )
        self._create_event(
            self.school_a,
            SchoolEngagement.EVENT_SCHOOL_VIEW,
            "actual-view-one",
            timezone.now(),
        )

        model_admin = SchoolAdmin(School, admin.site)
        request = RequestFactory().post("/")
        request.user = admin_user
        self.school_a.admin_managed_review_count_enabled = True
        self.school_a.admin_display_review_count = 45
        self.school_a.admin_managed_view_count_enabled = True
        self.school_a.admin_display_view_count = 900
        self.school_a.admin_managed_rating_enabled = True
        self.school_a.admin_display_rating = 4.4
        model_admin.save_model(
            request,
            self.school_a,
            SimpleNamespace(
                cleaned_data={
                    "count_change_reason": "Correcting a display setting",
                    "count_change_documentation": "Reviewed source documentation.",
                },
            ),
            change=True,
        )

        listing = APIClient().get(
            "/api/schools/schools/",
            {"search": self.school_a.school_name},
        )
        self.assertEqual(listing.status_code, 200)
        row = listing.data["results"][0]
        self.assertEqual(row["actual_review_count"], 1)
        self.assertEqual(row["review_count"], 1)
        self.assertEqual(row["display_review_count"], 45)
        self.assertTrue(row["review_count_admin_managed"])
        self.assertEqual(row["actual_view_count"], 1)
        self.assertEqual(row["verified_view_count"], 1)
        self.assertEqual(row["display_view_count"], 900)
        self.assertTrue(row["view_count_admin_managed"])
        self.assertEqual(row["average_rating"], 5.0)
        self.assertEqual(row["actual_average_rating"], 5.0)
        self.assertEqual(row["display_rating"], 4.4)
        self.assertTrue(row["rating_admin_managed"])
        self.assertEqual(Review.objects.filter(pk=review.pk).count(), 1)
        self.assertEqual(
            SchoolEngagement.objects.filter(
                school=self.school_a,
                event_type=SchoolEngagement.EVENT_SCHOOL_VIEW,
            ).count(),
            1,
        )
        audit = SchoolCountDisplayAudit.objects.get(school=self.school_a)
        self.assertEqual(audit.administrator, admin_user)
        self.assertEqual(audit.new_review_count, 45)
        self.assertEqual(audit.new_view_count, 900)
        self.assertEqual(float(audit.new_rating), 4.4)
        self.assertTrue(audit.new_rating_enabled)

        rating_summary = APIClient().get(
            "/api/reviews/summary/",
            {"school": str(self.school_a.school_id)},
        )
        self.assertEqual(rating_summary.status_code, 200)
        self.assertEqual(rating_summary.data["average_rating"], 5.0)
        self.assertEqual(rating_summary.data["display_rating"], 4.4)
        self.assertTrue(rating_summary.data["rating_admin_managed"])
        self.assertEqual(rating_summary.data["review_count"], 1)
        self.client.force_login(admin_user)
        management_page = self.client.get(
            reverse("admin:engagement_management"),
            {"q": self.school_a.school_name},
        )
        self.assertEqual(management_page.status_code, 200)
        self.assertContains(management_page, "Popularity &amp; Engagement Management")
        self.assertContains(management_page, "Admin-managed display figure")
        self.assertContains(management_page, "45")

        self._create_event(
            self.school_a,
            SchoolEngagement.EVENT_SCHOOL_VIEW,
            "actual-view-two",
            timezone.now(),
        )
        self.school_a.refresh_from_db()
        self.school_a.admin_managed_review_count_enabled = False
        self.school_a.admin_managed_view_count_enabled = False
        self.school_a.admin_managed_rating_enabled = False
        model_admin.save_model(
            request,
            self.school_a,
            SimpleNamespace(
                cleaned_data={
                    "count_change_reason": "Restoring actual counts",
                    "count_change_documentation": "Override no longer required.",
                },
            ),
            change=True,
        )

        listing = APIClient().get(
            "/api/schools/schools/",
            {"search": self.school_a.school_name},
        )
        row = listing.data["results"][0]
        self.assertEqual(row["actual_review_count"], 1)
        self.assertEqual(row["display_review_count"], 1)
        self.assertFalse(row["review_count_admin_managed"])
        self.assertEqual(row["actual_view_count"], 2)
        self.assertEqual(row["display_view_count"], 2)
        self.assertFalse(row["view_count_admin_managed"])
        self.assertEqual(row["display_rating"], 5.0)
        self.assertFalse(row["rating_admin_managed"])
        self.assertEqual(
            SchoolCountDisplayAudit.objects.filter(school=self.school_a).count(),
            2,
        )

    def test_non_super_admin_school_forms_cannot_edit_display_counts(self):
        model_admin = SchoolAdmin(School, admin.site)
        for role in (User.ROLE_STAFF_ADMIN, User.ROLE_SCHOOL_ADMIN):
            user = User.objects.create_user(
                username=f"count-display-{role.lower()}",
                password="secret",
                role=role,
                is_staff=True,
            )
            request = RequestFactory().get("/")
            request.user = user
            readonly = model_admin.get_readonly_fields(request, self.school_a)
            self.assertIn("admin_display_review_count", readonly)
            self.assertIn("admin_managed_review_count_enabled", readonly)
            self.assertIn("admin_display_view_count", readonly)
            self.assertIn("admin_managed_view_count_enabled", readonly)
            self.assertIn("admin_display_rating", readonly)
            self.assertIn("admin_managed_rating_enabled", readonly)
            form_class = model_admin.get_form(request, self.school_a)
            self.assertNotIn("admin_display_review_count", form_class.base_fields)
            self.assertNotIn("admin_display_view_count", form_class.base_fields)
            self.assertNotIn("admin_display_rating", form_class.base_fields)
            self.assertNotIn("count_change_reason", form_class.base_fields)

        form = SchoolAdminForm()
        with self.assertRaises(ValidationError):
            form.fields["admin_display_review_count"].clean(-1)
        with self.assertRaises(ValidationError):
            form.fields["admin_display_view_count"].clean(-1)
        for invalid_rating in ("-0.1", "5.1"):
            invalid_form = SchoolAdminForm(data={"admin_display_rating": invalid_rating})
            invalid_form.is_valid()
            self.assertIn("admin_display_rating", invalid_form.errors)

    def test_management_api_is_super_admin_only_and_exposes_real_counts(self):
        admin_user = User.objects.create_user(
            username="engagement-super-admin",
            password="secret",
            role=User.ROLE_SUPER_ADMIN,
        )
        Review.objects.create(
            school=self.school_a,
            rating=5,
            status=Review.STATUS_APPROVED,
            is_verified=True,
        )
        Review.objects.create(
            school=self.school_a,
            rating=1,
            status=Review.STATUS_PENDING,
            is_verified=True,
        )
        Review.objects.create(
            school=self.school_a,
            rating=2,
            status=Review.STATUS_REJECTED,
            is_verified=True,
        )
        self._create_event(
            self.school_a,
            SchoolEngagement.EVENT_SCHOOL_VIEW,
            "management-viewer",
            timezone.now(),
        )
        client = APIClient()
        parent_user = User.objects.create_user(
            username="engagement-parent-reader",
            password="secret",
            role=User.ROLE_PARENT,
        )
        client.force_authenticate(parent_user)
        self.assertEqual(
            client.get("/api/schools/engagement/management/").status_code,
            403,
        )
        client.force_authenticate(admin_user)
        response = client.get("/api/schools/engagement/management/")
        self.assertEqual(response.status_code, 200, response.data)
        school_stats = next(
            row
            for row in response.data["results"]
            if row["school_id"] == self.school_a.pk
        )
        self.assertEqual(school_stats["verified_reviews"], 1)
        self.assertEqual(school_stats["published_reviews"], 1)
        self.assertEqual(school_stats["pending_reviews"], 1)
        self.assertEqual(school_stats["rejected_reviews"], 1)
        self.assertEqual(school_stats["actual_tracked_views"], 1)
        self.assertEqual(school_stats["total_verified_views"], 1)
        self.assertEqual(school_stats["actual_review_count"], 1)
        self.assertEqual(school_stats["display_review_count"], 1)
        self.assertFalse(school_stats["review_count_admin_managed"])
        self.assertEqual(school_stats["actual_view_count"], 1)
        self.assertEqual(school_stats["display_view_count"], 1)
        self.assertFalse(school_stats["view_count_admin_managed"])

        listing = client.get(
            "/api/schools/schools/",
            {"search": self.school_a.school_name},
        )
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.data["results"][0]["verified_view_count"], 1)

        invalid_correction = client.post(
            f"/api/schools/engagement/management/{self.school_a.pk}/baseline/",
            {
                "corrected_baseline": 40,
                "reason": "Legacy count reconciliation",
                "documentation": "",
            },
            format="json",
        )
        self.assertEqual(invalid_correction.status_code, 400)
        correction = client.post(
            f"/api/schools/engagement/management/{self.school_a.pk}/baseline/",
            {
                "corrected_baseline": 40,
                "reason": "Legacy count reconciliation",
                "documentation": "Verified source export, ticket ENG-42.",
            },
            format="json",
        )
        self.assertEqual(correction.status_code, 200, correction.data)
        self.assertEqual(correction.data["previous_total"], 1)
        self.assertEqual(correction.data["corrected_total"], 41)

    def test_promotional_reach_deduplicates_for_24_hours_per_campaign_and_placement(self):
        promotion = FeaturedPromotion.objects.create(
            school=self.school_a,
            campaign_name="Spring campaign",
            reach_target=25,
        )
        factory = RequestFactory()
        first_request = factory.post("/api/schools/engagement/promotion-reach/")
        first_request.user = AnonymousUser()
        now = timezone.now()
        first = record_promotional_reach(
            promotion,
            FeaturedPromotion.PLACEMENT_PROMOTIONAL_BANNER,
            first_request,
            occurred_at=now,
        )
        self.assertTrue(first.created)
        self.assertIsNotNone(first.visitor_cookie)

        repeat_request = factory.post("/api/schools/engagement/promotion-reach/")
        repeat_request.user = AnonymousUser()
        repeat_request.COOKIES["be_visitor"] = first.visitor_cookie
        repeat = record_promotional_reach(
            promotion,
            FeaturedPromotion.PLACEMENT_PROMOTIONAL_BANNER,
            repeat_request,
            occurred_at=now + timedelta(hours=23, minutes=59),
        )
        self.assertFalse(repeat.created)

        next_day_request = factory.post("/api/schools/engagement/promotion-reach/")
        next_day_request.user = AnonymousUser()
        next_day_request.COOKIES["be_visitor"] = first.visitor_cookie
        next_day = record_promotional_reach(
            promotion,
            FeaturedPromotion.PLACEMENT_PROMOTIONAL_BANNER,
            next_day_request,
            occurred_at=now + timedelta(hours=24, minutes=1),
        )
        self.assertTrue(next_day.created)

        different_placement_request = factory.post(
            "/api/schools/engagement/promotion-reach/"
        )
        different_placement_request.user = AnonymousUser()
        different_placement_request.COOKIES["be_visitor"] = first.visitor_cookie
        different_placement = record_promotional_reach(
            promotion,
            FeaturedPromotion.PLACEMENT_SCHOOL_LISTING,
            different_placement_request,
            occurred_at=now + timedelta(hours=1),
        )
        self.assertTrue(different_placement.created)
        promotion.refresh_from_db()
        self.assertEqual(promotion.reach_count, 3)
        self.assertEqual(FeaturedPromotionReachIdentity.objects.count(), 2)

    def test_promotional_reach_endpoint_validates_campaign_placement_and_sets_cookie(self):
        promotion = FeaturedPromotion.objects.create(
            school=self.school_a,
            campaign_name="Banner campaign",
        )
        client = APIClient()
        payload = {
            "school_id": str(self.school_a.pk),
            "placement": FeaturedPromotion.PLACEMENT_PROMOTIONAL_BANNER,
        }

        first = client.post(
            "/api/schools/engagement/promotion-reach/",
            payload,
            format="json",
        )
        self.assertEqual(first.status_code, 200)
        self.assertTrue(first.data["recorded"])
        self.assertIn("be_visitor", first.cookies)

        repeat = client.post(
            "/api/schools/engagement/promotion-reach/",
            payload,
            format="json",
        )
        self.assertEqual(repeat.status_code, 200)
        self.assertFalse(repeat.data["recorded"])

        invalid_placement = client.post(
            "/api/schools/engagement/promotion-reach/",
            {
                "school_id": str(self.school_a.pk),
                "placement": FeaturedPromotion.PLACEMENT_SPONSORED_SECTION,
            },
            format="json",
        )
        self.assertEqual(invalid_placement.status_code, 200)
        self.assertFalse(invalid_placement.data["recorded"])
        promotion.refresh_from_db()
        self.assertEqual(promotion.reach_count, 1)

    def test_expired_promotions_are_deactivated_with_configuration_history(self):
        promotion = FeaturedPromotion.objects.create(
            school=self.school_a,
            campaign_name="Expired campaign",
            ends_on=timezone.localdate() - timedelta(days=1),
        )

        result = deactivate_expired_promotions.run()

        promotion.refresh_from_db()
        history = FeaturedPromotionHistory.objects.get(promotion=promotion)
        self.assertEqual(result, {"promotions_deactivated": 1})
        self.assertFalse(promotion.is_active)
        self.assertTrue(history.previous_configuration["is_active"])
        self.assertFalse(history.new_configuration["is_active"])
        self.assertIsNone(history.recorded_by)

    def test_campaign_changes_capture_previous_and_new_configuration(self):
        admin_user = User.objects.create_user(
            username="promotion-super-admin",
            password="secret",
            role=User.ROLE_SUPER_ADMIN,
        )
        promotion = FeaturedPromotion(
            school=self.school_a,
            campaign_name="Initial campaign",
            reach_target=100,
        )
        model_admin = FeaturedPromotionAdmin(FeaturedPromotion, admin.site)
        request = SimpleNamespace(user=admin_user)
        model_admin.save_model(request, promotion, Mock(), change=False)

        promotion.campaign_name = "Updated campaign"
        promotion.reach_target = 250
        model_admin.save_model(request, promotion, Mock(), change=True)

        history = FeaturedPromotionHistory.objects.order_by("recorded_at")
        self.assertEqual(history.count(), 2)
        change = history.last()
        self.assertEqual(
            change.previous_configuration["campaign_name"],
            "Initial campaign",
        )
        self.assertEqual(
            change.new_configuration["campaign_name"],
            "Updated campaign",
        )
        self.assertEqual(change.previous_configuration["reach_target"], 100)
        self.assertEqual(change.new_configuration["reach_target"], 250)
        self.assertEqual(change.recorded_by, admin_user)

    def test_popularity_aggregates_visitors_and_decays_older_events(self):
        now = timezone.now().replace(microsecond=0)
        config, _ = SchoolPopularityConfig.objects.get_or_create(config_id=1)
        config.rolling_window_days = 30
        config.half_life_days = 10
        config.quality_weight = 1
        config.review_saturation_count = 5
        config.save()

        for index in range(3):
            self._create_event(
                self.school_a,
                SchoolEngagement.EVENT_SCHOOL_VIEW,
                f"visitor-a-{index}",
                now,
            )
        self._create_event(
            self.school_a,
            SchoolEngagement.EVENT_SCHOOL_VIEW,
            "visitor-a-0",
            now - timedelta(days=5),
        )
        self._create_event(
            self.school_b,
            SchoolEngagement.EVENT_LISTING_CLICK,
            "visitor-b-click",
            now,
        )
        self._create_event(
            self.school_b,
            SchoolEngagement.EVENT_SCHOOL_VIEW,
            "visitor-b-view",
            now - timedelta(days=20),
        )

        self.assertEqual(recalculate_school_popularity(now=now), 2)

        popularity_a = SchoolPopularity.objects.get(school=self.school_a)
        popularity_b = SchoolPopularity.objects.get(school=self.school_b)
        self.assertEqual(popularity_a.unique_school_views, 3)
        self.assertAlmostEqual(float(popularity_a.engagement_score), 3, places=2)
        self.assertAlmostEqual(float(popularity_b.engagement_score), 2.25, places=2)
        self.assertGreater(popularity_a.popularity_score, popularity_b.popularity_score)

        response = APIClient().get("/api/schools/schools/popular/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data[0]["school_id"],
            str(self.school_a.school_id),
        )

    def test_verified_review_quality_contribution_is_capped(self):
        for _ in range(12):
            Review.objects.create(
                school=self.school_a,
                rating=5,
                status=Review.STATUS_PUBLISHED,
                is_verified=True,
            )

        recalculate_school_popularity()
        popularity = SchoolPopularity.objects.get(school=self.school_a)
        self.assertEqual(popularity.quality_score, 1)
        self.assertEqual(popularity.engagement_score, 0)

    def test_popular_endpoint_falls_back_to_verified_ratings_before_aggregation(self):
        Review.objects.create(
            school=self.school_a,
            rating=4,
            status=Review.STATUS_PUBLISHED,
            is_verified=True,
        )
        Review.objects.create(
            school=self.school_b,
            rating=5,
            status=Review.STATUS_PUBLISHED,
            is_verified=True,
        )

        response = APIClient().get("/api/schools/schools/popular/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data[0]["school_id"],
            str(self.school_b.school_id),
        )

    def test_shortlist_addition_is_recorded_only_on_first_save(self):
        parent = User.objects.create_user(
            username="engagement-parent",
            password="secret",
            role=User.ROLE_PARENT,
        )
        ParentProfile.objects.create(user=parent)
        client = APIClient()
        client.force_authenticate(parent)
        payload = {"school_id": str(self.school_a.school_id)}

        first = client.post(
            "/api/dashboards/parent/shortlist/",
            payload,
            format="json",
        )
        repeated = client.post(
            "/api/dashboards/parent/shortlist/",
            payload,
            format="json",
        )
        self.assertEqual(first.status_code, 201)
        self.assertEqual(repeated.status_code, 200)
        self.assertEqual(
            SchoolEngagement.objects.filter(
                school=self.school_a,
                event_type=SchoolEngagement.EVENT_SHORTLIST_ADD,
            ).count(),
            1,
        )

    def test_public_event_endpoint_rejects_non_public_schools_and_server_events(self):
        self.school_a.status = False
        self.school_a.save(update_fields=["status"])
        response = APIClient().post(
            "/api/schools/engagement/",
            {
                "school_id": str(self.school_a.school_id),
                "event_type": SchoolEngagement.EVENT_SCHOOL_VIEW,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 404)

        invalid_event = APIClient().post(
            "/api/schools/engagement/",
            {
                "school_id": str(self.school_b.school_id),
                "event_type": SchoolEngagement.EVENT_ENQUIRY_SUBMIT,
            },
            format="json",
        )
        self.assertEqual(invalid_event.status_code, 400)
        self.assertEqual(SchoolEngagement.objects.count(), 0)

    def test_admin_can_review_rankings_events_weights_and_scoring_settings(self):
        admin_user = User.objects.create_superuser(
            username="engagement-admin",
            email="engagement-admin@boardingedu.test",
            password="secret",
        )
        client = APIClient()
        client.force_login(admin_user)

        for route_name in (
            "admin:schools_schoolpopularity_changelist",
            "admin:schools_schoolengagement_changelist",
            "admin:schools_schoolengagementweight_changelist",
            "admin:schools_schoolpopularityconfig_change",
        ):
            args = [1] if route_name.endswith("_change") else None
            response = client.get(reverse(route_name, args=args))
            self.assertEqual(response.status_code, 200, route_name)

    def _create_event(self, school, event_type, identity_hash, occurred_at):
        SchoolEngagement.objects.create(
            school=school,
            event_type=event_type,
            identity_hash=identity_hash,
            dedupe_bucket=occurred_at.date(),
            occurred_at=occurred_at,
        )
