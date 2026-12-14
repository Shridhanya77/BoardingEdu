import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.test.utils import override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from apps.fees.models import AcademicYear
from apps.schools.models import Board
from apps.users.models import User
from .models import (
    BrandingSettings, HomepageBanner, LegalDocument, MediaAsset, PageSection, SiteSettings,
    RedirectRule, SEOSettings, WebsitePage,
)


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

    def test_listing_seo_admin_saves_filters_and_redirects_changed_urls(self):
        board = Board.objects.create(
            board_code="SEO-CBSE",
            board_name="SEO CBSE",
            slug="seo-cbse",
        )
        academic_year = AcademicYear.objects.create(
            year_code="2026-27",
            year_name="Academic Year 2026-27",
            start_date="2026-04-01",
            end_date="2027-03-31",
        )
        admin_client = Client()
        admin_client.force_login(self.super_admin)
        data = {
            "path": "/best-boys-boarding-schools-2026-27/",
            "title": "Best Boys Boarding Schools 2026-27",
            "description": "Compare boys boarding schools for 2026-27.",
            "keywords": "boys boarding schools, 2026-27",
            "canonical_url": "",
            "robots": "index,follow",
            "sitemap_include": "on",
            "open_graph": "{}",
            "twitter_card": "{}",
            "structured_data": "{}",
            "listing_category": "BOARDING_SCHOOLS",
            "listing_board": str(board.pk),
            "listing_gender": "BOYS",
            "listing_academic_year": str(academic_year.pk),
            "listing_ordering": "-review_count",
            "_save": "Save",
        }

        response = admin_client.post(
            reverse("admin:website_seosettings_add"),
            data,
        )
        self.assertEqual(response.status_code, 302)
        setting = SEOSettings.objects.get(path=data["path"])
        self.assertEqual(setting.listing_board_id, board.pk)
        self.assertEqual(setting.listing_gender, "BOYS")
        self.assertEqual(setting.listing_academic_year_id, academic_year.pk)

        data["path"] = "/top-boys-boarding-schools-2026-27/"
        response = admin_client.post(
            reverse("admin:website_seosettings_change", args=(setting.pk,)),
            data,
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            RedirectRule.objects.filter(
                source_path="/best-boys-boarding-schools-2026-27/",
                destination_path=data["path"],
                status_code=301,
                enabled=True,
            ).exists(),
        )

    def test_website_admin_index_groups_every_available_model(self):
        admin_client = Client()
        admin_client.force_login(self.super_admin)

        response = admin_client.get("/admin/website/")

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "admin/website/app_index.html")
        for section in (
            "Site setup",
            "Pages &amp; content",
            "SEO &amp; URLs",
            "Operations &amp; history",
        ):
            with self.subTest(section=section):
                self.assertContains(response, section)
        self.assertEqual(len(response.context["app_list"]), 1)
        for model in response.context["app_list"][0]["models"]:
            with self.subTest(model=model["object_name"]):
                self.assertContains(response, model["name"])

    @override_settings(
        STORAGES={
            "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
            "staticfiles": {
                "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
            },
        },
    )
    def test_category_changelist_requires_explicit_edit_action(self):
        from .models import InstitutionCategoryConfig

        category = InstitutionCategoryConfig.objects.get(category_key="DAY_SCHOOLS")
        admin_client = Client()
        admin_client.force_login(self.super_admin)

        response = admin_client.get(
            reverse("admin:website_institutioncategoryconfig_changelist")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            reverse(
                "admin:website_institutioncategoryconfig_change",
                args=(category.pk,),
            ),
        )
        self.assertContains(response, ">Edit</a>")
        changelist = response.context["cl"]
        self.assertEqual(changelist.list_display_links, ())
        self.assertFalse(changelist.list_editable)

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

    def test_public_page_templates_and_placed_banners_are_editable(self):
        page = WebsitePage.objects.get(slug="city")
        storage_override = override_settings(
            STORAGES={
                "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
                "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
            },
        )
        with tempfile.TemporaryDirectory() as media_root, storage_override, override_settings(MEDIA_ROOT=media_root):
            image = MediaAsset.objects.create(
                title="City background",
                alt_text="City skyline",
                file=SimpleUploadedFile("city-background.jpg", b"test-image", content_type="image/jpeg"),
            )
            PageSection.objects.create(
                page=page,
                section_type="HERO",
                title="City page heading",
                background_color="#123456",
                background_image=image,
                content={"description": "Editable city introduction"},
                status="PUBLISHED",
            )
            page_response = self.client.get("/api/website/pages/city/")
        self.assertEqual(page_response.status_code, 200)
        section = page_response.json()["sections"][0]
        self.assertEqual(section["title"], "City page heading")
        self.assertEqual(section["background_color"], "#123456")
        self.assertIn("city-background.jpg", section["background_image_url"])
        self.assertEqual(section["background_image_alt"], "City skyline")

        HomepageBanner.objects.create(
            banner_number=999,
            name="City banner",
            placement="CITY",
            heading="A city banner",
            status="PUBLISHED",
        )
        config_response = self.client.get("/api/website/public/config/")
        self.assertEqual(config_response.status_code, 200)
        banner = next(
            item for item in config_response.json()["banners"]
            if item["banner_number"] == 999
        )
        self.assertEqual(banner["placement"], "CITY")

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

    def test_public_config_returns_the_latest_admin_changes(self):
        BrandingSettings.load()
        self.client.get("/api/website/public/config/")
        self.client.force_authenticate(self.super_admin)
        update = self.client.patch(
            "/api/website/branding/1/",
            {"primary_color": "#345678"},
            format="json",
        )
        self.assertEqual(update.status_code, 200)

        self.client.force_authenticate(user=None)
        response = self.client.get("/api/website/public/config/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["branding"]["primary_color"], "#345678")
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_character_limit_rejects_text_that_is_too_long(self):
        from .models import ManagedText

        text = ManagedText.objects.get(key="home.hero.heading")
        self.client.force_authenticate(self.super_admin)
        response = self.client.patch(
            f"/api/website/texts/{text.key}/",
            {"value": "X" * (text.max_characters + 1)},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_listing_read_more_body_accepts_ten_thousand_characters_only(self):
        from .models import ManagedText

        text = ManagedText.objects.get(key="listing.read_more.day.content")
        self.assertEqual(text.max_characters, 10000)
        self.client.force_authenticate(self.super_admin)

        accepted = self.client.patch(
            f"/api/website/texts/{text.key}/",
            {"value": "x" * 10000, "status": "PUBLISHED"},
            format="json",
        )
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(accepted.json()["current_characters"], 10000)

        rejected = self.client.patch(
            f"/api/website/texts/{text.key}/",
            {"value": "x" * 10001, "status": "PUBLISHED"},
            format="json",
        )
        self.assertEqual(rejected.status_code, 400)

    def test_public_config_exposes_categories_and_active_school_url_template(self):
        response = self.client.get("/api/website/public/config/")
        keys = {item["category_key"] for item in response.json()["categories"]}
        self.assertIn("BOARDING_SCHOOLS", keys)
        self.assertIn("DAY_SCHOOLS", keys)
        self.assertIn("ENGINEERING_COLLEGES", keys)
        school_template = next(
            item for item in response.json()["url_templates"] if item["key"] == "school_detail"
        )
        self.assertEqual(school_template["pattern"], "/{slug}/{city}/{state}/{country}/")

    def test_url_dry_run_supports_school_first_pattern_without_rewriting_slugs(self):
        self.client.force_authenticate(self.super_admin)
        new_pattern = self.client.post(
            "/api/website/url-templates/school_detail/dry-run/",
            {"pattern": "/{slug}/{city}/{state}/{country}/"},
            format="json",
        )
        self.assertEqual(new_pattern.status_code, 200)
        self.assertEqual(new_pattern.json()["slugs_that_would_change"], 0)
        self.assertEqual(new_pattern.json()["redirects_that_would_be_created"], 0)
        self.assertIn("permanent redirect", new_pattern.json()["detail"])
        response = self.client.post(
            "/api/website/url-templates/school_detail/dry-run/",
            {"pattern": "/{country}/{state}/{city}/{slug}/"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["slugs_that_would_change"], 0)
        rejected = self.client.post(
            "/api/website/url-templates/school_detail/dry-run/",
            {"pattern": "/colleges/{slug}/"},
            format="json",
        )
        self.assertEqual(rejected.status_code, 400)

    def test_cms_page_route_changes_create_a_redirect_without_empty_destinations(self):
        from .models import RedirectRule

        page = WebsitePage.objects.create(
            title="Admissions",
            slug="admissions",
            url_pattern="/information/{slug}/",
        )
        page.slug = "admissions-guide"
        page.url_pattern = "/guides/{slug}/"
        page.save()

        redirect = RedirectRule.objects.get(source_path="/information/admissions/")
        self.assertEqual(redirect.destination_path, "/guides/admissions-guide/")
        self.assertTrue(redirect.enabled)

        page.url_pattern = ""
        page.save()
        self.assertFalse(
            RedirectRule.objects.filter(
                source_path="/guides/admissions-guide/",
                destination_path="",
            ).exists()
        )

    def test_url_template_changes_create_templated_redirects(self):
        from .models import RedirectRule, UrlTemplate

        template = UrlTemplate.objects.get(key="school_detail")
        previous = template.pattern
        template.pattern = "/{country}/{state}/{city}/{slug}/"
        template.save()

        redirect = RedirectRule.objects.get(source_path=previous)
        self.assertEqual(redirect.destination_path, template.pattern)
        self.assertTrue(redirect.enabled)

    def test_email_template_rejects_unknown_variables(self):
        self.client.force_authenticate(self.super_admin)
        response = self.client.patch(
            "/api/website/email-templates/login_otp/",
            {"subject": "Hello {not_a_variable}", "text_content": "{otp_code} expires in {expiry_minutes}"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_staff_cannot_read_email_templates(self):
        self.client.force_authenticate(self.staff)
        response = self.client.get("/api/website/email-templates/")
        self.assertEqual(response.status_code, 403)

    def test_published_homepage_heading_reaches_public_config(self):
        from .models import ManagedText

        text = ManagedText.objects.get(key="home.hero.heading")
        self.client.force_authenticate(self.super_admin)
        response = self.client.patch(
            f"/api/website/texts/{text.key}/",
            {"value": "Discover the Best Schools", "status": "PUBLISHED"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.client.force_authenticate(user=None)
        public = self.client.get("/api/website/public/config/")
        match = next(item for item in public.json()["texts"] if item["key"] == "home.hero.heading")
        self.assertEqual(match["value"], "Discover the Best Schools")
        featured = next(item for item in public.json()["texts"] if item["key"] == "home.featured.heading")
        self.assertEqual(featured["value"], "Featured schools")

    def test_listing_read_more_copy_tokens_are_available_in_public_config(self):
        from .models import ManagedText

        text = ManagedText.objects.get(key="listing.read_more.day.heading")
        self.assertIn("{category}", text.default_value)
        self.assertIn("{place}", text.default_value)
        details = ManagedText.objects.get(key="listing.read_more.details.overview")
        self.assertIn("{count}", details.default_value)
        ranking_text = ManagedText.objects.get(
            key="listing.read_more.popular.boarding.description",
        )
        self.assertIn("{popular_count}", ranking_text.default_value)

        self.client.force_authenticate(self.super_admin)
        update = self.client.patch(
            f"/api/website/texts/{text.key}/",
            {"value": "Explore {category} near {place}", "status": "PUBLISHED"},
            format="json",
        )
        self.assertEqual(update.status_code, 200)
        detail_update = self.client.patch(
            f"/api/website/texts/{details.key}/",
            {
                "value": "{count} {school_word} for {category} near {place}",
                "status": "PUBLISHED",
            },
            format="json",
        )
        self.assertEqual(detail_update.status_code, 200)
        ranking_update = self.client.patch(
            f"/api/website/texts/{ranking_text.key}/",
            {
                "value": "Explore {popular_count} {category} near {place}",
                "status": "PUBLISHED",
            },
            format="json",
        )
        self.assertEqual(ranking_update.status_code, 200)

        self.client.force_authenticate(user=None)
        public = self.client.get("/api/website/public/config/")
        match = next(item for item in public.json()["texts"] if item["key"] == text.key)
        self.assertEqual(match["value"], "Explore {category} near {place}")
        details_match = next(item for item in public.json()["texts"] if item["key"] == details.key)
        self.assertEqual(
            details_match["value"],
            "{count} {school_word} for {category} near {place}",
        )
        ranking_match = next(
            item for item in public.json()["texts"] if item["key"] == ranking_text.key
        )
        self.assertEqual(
            ranking_match["value"],
            "Explore {popular_count} {category} near {place}",
        )

    def test_school_claim_copy_is_available_and_editable_in_public_config(self):
        from .models import ManagedText

        heading = ManagedText.objects.get(key="profile.claim.heading")
        description = ManagedText.objects.get(key="profile.claim.description")
        button_background = ManagedText.objects.get(
            key="profile.claim.color.button_bg",
        )
        self.assertIn("authorized representative", heading.default_value)
        self.assertIn("parent enquiries", description.default_value)
        self.assertEqual(button_background.field_type, "COLOR")

        self.client.force_authenticate(self.super_admin)
        update = self.client.patch(
            f"/api/website/texts/{heading.key}/",
            {"value": "Represent this school?", "status": "PUBLISHED"},
            format="json",
        )
        self.assertEqual(update.status_code, 200)
        color_update = self.client.patch(
            f"/api/website/texts/{button_background.key}/",
            {"value": "#123456", "status": "PUBLISHED"},
            format="json",
        )
        self.assertEqual(color_update.status_code, 200)

        self.client.force_authenticate(user=None)
        public = self.client.get("/api/website/public/config/")
        self.assertEqual(public.status_code, 200)
        match = next(
            item for item in public.json()["texts"] if item["key"] == heading.key
        )
        self.assertEqual(match["value"], "Represent this school?")
        enabled = next(
            item
            for item in public.json()["texts"]
            if item["key"] == "profile.claim.enabled"
        )
        self.assertEqual(enabled["value"], "true")
        button_background_match = next(
            item
            for item in public.json()["texts"]
            if item["key"] == button_background.key
        )
        self.assertEqual(button_background_match["value"], "#123456")

    def test_disabled_homepage_section_is_hidden_publicly(self):
        section = PageSection.objects.get(page__slug="home", section_type="FEATURED")
        section.enabled = False
        section.save(update_fields=["enabled"])
        response = self.client.get("/api/website/pages/home/")
        self.assertEqual(response.status_code, 200)
        types = [item["section_type"] for item in response.json()["sections"]]
        self.assertNotIn("FEATURED", types)
        self.client.force_authenticate(self.super_admin)
        admin_view = self.client.get("/api/website/pages/home/")
        admin_types = [item["section_type"] for item in admin_view.json()["sections"]]
        self.assertIn("FEATURED", admin_types)

    def test_homepage_seo_record_is_public(self):
        response = self.client.get("/api/website/public/config/")
        paths = {item["path"] for item in response.json()["seo"]["items"]}
        self.assertIn("/", paths)

    def test_clear_override_restores_default_text(self):
        from .models import ManagedText

        text = ManagedText.objects.get(key="listing.filters.heading")
        self.client.force_authenticate(self.super_admin)
        self.client.patch(
            f"/api/website/texts/{text.key}/",
            {"value": "Custom heading", "status": "PUBLISHED"},
            format="json",
        )
        clear = self.client.post(f"/api/website/texts/{text.key}/clear_override/")
        self.assertEqual(clear.status_code, 200)
        self.assertEqual(clear.json()["value"], "")
        public = self.client.get("/api/website/public/config/")
        match = next(item for item in public.json()["texts"] if item["key"] == text.key)
        self.assertEqual(match["value"], text.default_value)
        self.assertFalse(match["is_overridden"])

    def test_character_limit_is_fixed_in_code(self):
        from .models import ManagedText

        text = ManagedText.objects.get(key="home.hero.heading")
        self.client.force_authenticate(self.super_admin)
        response = self.client.patch(
            f"/api/website/texts/{text.key}/",
            {"value": "X" * (text.max_characters + 1)},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Maximum allowed", str(response.json()))

    def test_institution_category_contact_label_in_public_config(self):
        from .models import InstitutionCategoryConfig

        category = InstitutionCategoryConfig.objects.get(category_key="DAY_SCHOOLS")
        category.contact_call_label = "Contact"
        category.save(update_fields=["contact_call_label"])
        response = self.client.get("/api/website/public/config/")
        match = next(item for item in response.json()["categories"] if item["category_key"] == "DAY_SCHOOLS")
        self.assertEqual(match["contact_call_label"], "Contact")

    def test_school_profile_path_uses_template_tokens(self):
        from unittest.mock import Mock

        from .services import school_profile_path_for_school

        school = Mock()
        school.slug = "doon-school"
        school.country = Mock(slug="india", country_name="India")
        school.state = Mock(slug="uttarakhand", state_name="Uttarakhand")
        school.city = Mock(slug="dehradun", city_name="Dehradun")
        school.location = None
        school.primary_url_category = ""
        school.school_types.all.return_value = []
        path = school_profile_path_for_school(
            school,
            pattern="/{country}/{state}/{city}/{slug}/",
        )
        self.assertEqual(path, "/india/uttarakhand/dehradun/doon-school/")
        path_without_location = school_profile_path_for_school(
            school,
            pattern="/{country}/{state}/{locality}/{city}/{slug}/",
        )
        self.assertEqual(
            path_without_location,
            "/india/uttarakhand/dehradun/doon-school/",
        )

    def test_school_slug_change_creates_profile_redirect(self):
        from apps.schools.models import School

        from .models import RedirectRule

        school = School.objects.select_related("country", "state", "city").first()
        if not school:
            self.skipTest("No school in database.")
        previous = school.slug
        school.slug = f"{previous}-renamed-test"
        school.save()
        from .services import school_profile_path_for_school

        expected_new = school_profile_path_for_school(school)
        expected_old = school_profile_path_for_school(school, slug=previous)
        self.assertTrue(
            RedirectRule.objects.filter(
                source_path=expected_old,
                destination_path=expected_new,
                enabled=True,
            ).exists(),
        )
        school.slug = previous
        school.save()

    def test_primary_school_category_change_redirects_the_existing_profile(self):
        from apps.schools.models import School

        from .models import RedirectRule
        from .services import school_profile_path_for_school

        school = School.objects.select_related(
            "country",
            "state",
            "city",
        ).first()
        if not school:
            self.skipTest("No school in database.")

        previous_category = school.primary_url_category
        if previous_category == "BOARDING_SCHOOLS":
            school.primary_url_category = "DAY_SCHOOLS"
        else:
            school.primary_url_category = "BOARDING_SCHOOLS"
        school.save(update_fields=["primary_url_category"])

        expected_new = school_profile_path_for_school(school)
        expected_old = school_profile_path_for_school(
            school,
            category_key=previous_category,
        )
        self.assertNotEqual(expected_old, expected_new)
        self.assertTrue(
            RedirectRule.objects.filter(
                source_path=expected_old,
                destination_path=expected_new,
                enabled=True,
            ).exists(),
        )

    def test_institution_seo_override_exposes_url_placeholders(self):
        from apps.schools.models import School

        from .models import InstitutionSEOOverride

        school = School.objects.first()
        if not school:
            self.skipTest("No school in database.")
        override, _ = InstitutionSEOOverride.objects.get_or_create(school=school)
        self.client.force_authenticate(self.super_admin)
        response = self.client.get(f"/api/website/institution-seo/{override.override_id}/")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("{slug}", [row["token"] for row in body["url_placeholders"]])
        self.assertEqual(body["profile_slug"], school.slug)

    def test_institution_category_listing_slug_in_public_config(self):
        from .models import InstitutionCategoryConfig, RedirectRule

        category = InstitutionCategoryConfig.objects.get(category_key="BOARDING_SCHOOLS")
        previous = category.listing_slug
        category.listing_slug = "schools"
        category.save()
        response = self.client.get("/api/website/public/config/")
        match = next(item for item in response.json()["categories"] if item["category_key"] == "BOARDING_SCHOOLS")
        self.assertEqual(match["listing_slug"], "schools")
        self.assertTrue(
            RedirectRule.objects.filter(
                source_path=f"/schools/{previous}/",
                destination_path="/schools/schools/",
            ).exists(),
        )
        category.listing_slug = previous
        category.save(update_fields=["listing_slug"])

    def test_institution_category_listing_slug_unique(self):
        from .models import InstitutionCategoryConfig

        boarding = InstitutionCategoryConfig.objects.get(category_key="BOARDING_SCHOOLS")
        self.client.force_authenticate(self.super_admin)
        response = self.client.patch(
            f"/api/website/categories/{boarding.category_key}/",
            {"listing_slug": InstitutionCategoryConfig.objects.get(category_key="DAY_SCHOOLS").listing_slug},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("already used", str(response.json()))

    def test_institution_category_contact_label_limit(self):
        from .models import InstitutionCategoryConfig

        category = InstitutionCategoryConfig.objects.get(category_key="DAY_SCHOOLS")
        self.client.force_authenticate(self.super_admin)
        response = self.client.patch(
            f"/api/website/categories/{category.category_key}/",
            {"contact_call_label": "X" * 41},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Maximum allowed", str(response.json()))

    @override_settings(
        STORAGES={
            "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
            "staticfiles": {
                "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
            },
        },
    )
    def test_institution_category_admin_saves_and_validates_fields_without_server_error(self):
        from .models import InstitutionCategoryConfig

        category = InstitutionCategoryConfig.objects.get(category_key="DAY_SCHOOLS")
        admin_client = Client()
        admin_client.force_login(self.super_admin)
        url = reverse(
            "admin:website_institutioncategoryconfig_change",
            args=(category.pk,),
        )
        data = {
            "display_name": category.display_name,
            "title": category.title,
            "description": category.description,
            "heading": category.heading,
            "subtitle": category.subtitle,
            "seo_title": category.seo_title,
            "meta_description": category.meta_description,
            "canonical_path": category.canonical_path,
            "listing_slug": category.listing_slug,
            "contact_phone": category.contact_phone,
            "contact_call_label": "Admissions",
            "whatsapp_number": category.whatsapp_number,
            "enquiry_email": category.enquiry_email,
            "cta_text": category.cta_text,
            "cta_url": category.cta_url,
            "is_active": "on" if category.is_active else "",
            "show_contact": "on" if category.show_contact else "",
            "display_order": category.display_order,
            "_save": "Save",
        }

        response = admin_client.post(url, data)
        self.assertEqual(response.status_code, 302)
        category.refresh_from_db()
        self.assertEqual(category.contact_call_label, "Admissions")

        invalid_slug_response = admin_client.post(
            url,
            {**data, "listing_slug": "invalid/slug"},
        )
        self.assertEqual(invalid_slug_response.status_code, 200)
        self.assertContains(invalid_slug_response, "<code>{country}</code>")
        self.assertIn(
            "listing_slug",
            invalid_slug_response.context["adminform"].form.errors,
        )

        over_limit_response = admin_client.post(
            url,
            {**data, "contact_call_label": "A" * 41},
        )
        self.assertEqual(over_limit_response.status_code, 200)
        self.assertIn(
            "contact_call_label",
            over_limit_response.context["adminform"].form.errors,
        )

    def test_institution_seo_override_exposed_on_school_detail(self):
        from apps.schools.models import School

        from .models import InstitutionSEOOverride

        school = School.objects.filter(status=True).first()
        if not school:
            self.skipTest("No published school in test database.")
        InstitutionSEOOverride.objects.update_or_create(
            school=school,
            defaults={
                "seo_title": "CMS SEO Title Example",
                "meta_description": "CMS meta description example.",
                "canonical_path": "/india/example-state/example-city/example-school/",
            },
        )
        response = self.client.get(f"/api/schools/schools/{school.school_id}/")
        self.assertEqual(response.status_code, 200)
        cms_seo = response.json().get("cms_seo")
        self.assertEqual(cms_seo["seo_title"], "CMS SEO Title Example")
