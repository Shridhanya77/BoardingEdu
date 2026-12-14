import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError as DRFValidationError


class SingletonModel(models.Model):
    singleton_id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        self.singleton_id = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(singleton_id=1)
        return obj


class PublishableModel(models.Model):
    STATUS_DRAFT = "DRAFT"
    STATUS_PUBLISHED = "PUBLISHED"
    STATUS_SCHEDULED = "SCHEDULED"
    STATUS_ARCHIVED = "ARCHIVED"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_PUBLISHED, "Published"),
        (STATUS_SCHEDULED, "Scheduled"),
        (STATUS_ARCHIVED, "Archived"),
    ]

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT, db_index=True)
    publish_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        abstract = True


class SiteSettings(SingletonModel):
    website_name = models.CharField(max_length=160, default="BoardingEdu")
    tagline = models.CharField(max_length=240, blank=True)
    description = models.TextField(blank=True)
    website_url = models.URLField(blank=True)
    primary_domain = models.CharField(max_length=255, blank=True)
    canonical_url = models.URLField(blank=True)
    frontend_base_url = models.URLField(blank=True)
    support_email = models.EmailField(blank=True)
    contact_email = models.EmailField(blank=True)
    support_phone = models.CharField(max_length=40, blank=True)
    whatsapp_number = models.CharField(max_length=40, blank=True)
    contact_address = models.TextField(blank=True)
    default_language = models.CharField(max_length=20, default="en")
    default_country = models.CharField(max_length=80, default="India")
    default_currency = models.CharField(max_length=10, default="INR")
    timezone = models.CharField(max_length=80, default="Asia/Kolkata")
    copyright_text = models.CharField(max_length=300, blank=True)
    copyright_year_mode = models.CharField(
        max_length=10,
        choices=[("AUTO", "Automatic"), ("MANUAL", "Manual")],
        default="AUTO",
    )
    copyright_year = models.PositiveSmallIntegerField(null=True, blank=True)
    maintenance_mode = models.BooleanField(default=False)
    maintenance_message = models.TextField(blank=True)
    show_contact_strip = models.BooleanField(default=True)
    registration_enabled = models.BooleanField(default=True)
    enquiry_enabled = models.BooleanField(default=True)
    announcement_bar = models.JSONField(default=dict, blank=True)
    cookie_consent = models.JSONField(default=dict, blank=True)
    analytics = models.JSONField(default=dict, blank=True)
    feature_toggles = models.JSONField(default=dict, blank=True)
    default_pagination = models.PositiveIntegerField(default=20)
    social_urls = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class BrandingSettings(SingletonModel):
    brand_name = models.CharField(max_length=160, default="BoardingEdu")
    tagline = models.CharField(max_length=240, blank=True)
    description = models.TextField(blank=True)
    main_logo = models.ImageField(upload_to="website/logos/", blank=True)
    header_logo = models.ImageField(upload_to="website/logos/", blank=True)
    footer_logo = models.ImageField(upload_to="website/logos/", blank=True)
    mobile_logo = models.ImageField(upload_to="website/logos/", blank=True)
    dark_logo = models.ImageField(upload_to="website/logos/", blank=True)
    light_logo = models.ImageField(upload_to="website/logos/", blank=True)
    favicon = models.ImageField(upload_to="website/logos/", blank=True)
    apple_touch_icon = models.ImageField(upload_to="website/logos/", blank=True)
    social_sharing_image = models.ImageField(upload_to="website/media/", blank=True)
    open_graph_image = models.ImageField(upload_to="website/media/", blank=True)
    admin_logo = models.ImageField(upload_to="website/logos/", blank=True)
    placeholder_image = models.ImageField(upload_to="website/media/", blank=True)
    logo_alt = models.CharField(max_length=160, blank=True, default="BoardingEdu")
    primary_color = models.CharField(max_length=20, default="#0f3d2e")
    secondary_color = models.CharField(max_length=20, default="#17456b")
    accent_color = models.CharField(max_length=20, default="#c5a24a")
    background_color = models.CharField(max_length=20, default="#ffffff")
    surface_color = models.CharField(max_length=20, default="#f7f9fc")
    text_color = models.CharField(max_length=20, default="#12243a")
    heading_color = models.CharField(max_length=20, default="#12243a")
    nav_background = models.CharField(max_length=20, default="#ffffff")
    nav_text = models.CharField(max_length=20, default="#344b63")
    footer_background = models.CharField(max_length=20, default="#04101f")
    footer_text = models.CharField(max_length=20, default="#d4e1f2")
    button_background = models.CharField(max_length=20, blank=True, default="")
    button_text = models.CharField(max_length=20, default="#ffffff")
    link_color = models.CharField(max_length=20, default="#17456b")
    border_color = models.CharField(max_length=20, default="#e8edf2")
    button_radius = models.PositiveSmallIntegerField(default=8)
    font_family = models.CharField(max_length=160, default="Inter")
    heading_font = models.CharField(max_length=160, default="Inter")
    updated_at = models.DateTimeField(auto_now=True)


class MediaAsset(models.Model):
    media_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file = models.FileField(upload_to="website/media/")
    title = models.CharField(max_length=240, blank=True)
    alt_text = models.CharField(max_length=240, blank=True)
    description = models.TextField(blank=True)
    folder = models.CharField(max_length=160, blank=True)
    category = models.CharField(max_length=80, blank=True)
    mime_type = models.CharField(max_length=120, blank=True)
    size_bytes = models.PositiveBigIntegerField(default=0)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class WebsitePage(PublishableModel):
    page_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    url_pattern = models.CharField(
        max_length=500,
        blank=True,
        help_text="Public route for this page. Use {slug} for the page slug; leave blank to keep it unrouted.",
    )
    page_type = models.CharField(max_length=80, default="CONTENT")
    description = models.TextField(blank=True)
    is_homepage = models.BooleanField(default=False)
    seo_title = models.CharField(max_length=200, blank=True)
    seo_description = models.TextField(blank=True)
    seo_keywords = models.CharField(max_length=500, blank=True)
    canonical_url = models.URLField(blank=True)
    robots = models.CharField(max_length=100, default="index,follow")
    sitemap_include = models.BooleanField(default=True)
    structured_data = models.JSONField(default=dict, blank=True)
    open_graph = models.JSONField(default=dict, blank=True)
    twitter_card = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["title"]

    def clean(self):
        if not self.url_pattern:
            return
        from .services import validate_cms_page_pattern

        try:
            self.url_pattern = validate_cms_page_pattern(
                self.url_pattern,
                exclude_id=self.pk,
            )
        except DRFValidationError as error:
            raise ValidationError({"url_pattern": str(error.detail)}) from error

    @transaction.atomic
    def save(self, *args, **kwargs):
        previous = None
        if self.pk:
            previous = type(self).objects.filter(pk=self.pk).values("slug", "url_pattern").first()
        if self.is_homepage:
            WebsitePage.objects.exclude(pk=self.pk).update(is_homepage=False)
        super().save(*args, **kwargs)
        if (
            previous
            and previous["url_pattern"]
            and self.url_pattern
            and (
                previous["url_pattern"] != self.url_pattern
                or previous["slug"] != self.slug
            )
        ):
            old_path = previous["url_pattern"].replace("{slug}", previous["slug"])
            new_path = self.url_pattern.replace("{slug}", self.slug)
            if old_path != new_path:
                RedirectRule.objects.update_or_create(
                    source_path=old_path,
                    defaults={
                        "destination_path": new_path,
                        "status_code": 301,
                        "enabled": True,
                    },
                )


class PageSection(PublishableModel):
    section_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    page = models.ForeignKey(WebsitePage, on_delete=models.CASCADE, related_name="sections")
    section_type = models.CharField(max_length=80)
    title = models.CharField(max_length=240, blank=True)
    subtitle = models.CharField(max_length=500, blank=True)
    content = models.JSONField(default=dict, blank=True)
    default_title = models.CharField(max_length=240, blank=True)
    default_subtitle = models.CharField(max_length=500, blank=True)
    default_content = models.JSONField(default=dict, blank=True)
    default_background_color = models.CharField(max_length=20, blank=True)
    background_color = models.CharField(max_length=20, blank=True)
    background_image = models.ForeignKey(MediaAsset, null=True, blank=True, on_delete=models.SET_NULL)
    sort_order = models.PositiveIntegerField(default=0)
    enabled = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "created_at"]


class NavigationMenu(models.Model):
    menu_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    key = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=160)
    enabled = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)


class NavigationItem(models.Model):
    item_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    menu = models.ForeignKey(NavigationMenu, on_delete=models.CASCADE, related_name="items")
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="children")
    label = models.CharField(max_length=160)
    url = models.CharField(max_length=500)
    sort_order = models.PositiveIntegerField(default=0)
    enabled = models.BooleanField(default=True)
    external = models.BooleanField(default=False)
    open_in_new_tab = models.BooleanField(default=False)
    css_class = models.CharField(max_length=160, blank=True)

    class Meta:
        ordering = ["sort_order", "label"]


class FooterSettings(SingletonModel):
    logo = models.ImageField(upload_to="website/logos/", blank=True)
    company_description = models.TextField(blank=True)
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    email = models.EmailField(blank=True)
    copyright_text = models.CharField(max_length=300, default="© 2026 BoardingEdu Technologies Pvt. Ltd. · All rights reserved.")
    columns = models.JSONField(default=list, blank=True)
    social_links = models.JSONField(default=list, blank=True)
    legal_links = models.JSONField(default=list, blank=True)
    disclaimers = models.JSONField(default=list, blank=True)


class LegalDocument(PublishableModel):
    document_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document_type = models.CharField(max_length=80, db_index=True)
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    content = models.TextField(blank=True)
    effective_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["title"]


class SEOSettings(models.Model):
    LISTING_CATEGORY_CHOICES = [
        ("DAY_SCHOOLS", "Day schools"),
        ("BOARDING_SCHOOLS", "Boarding schools"),
        ("DAY_BOARDING_SCHOOLS", "Day boarding schools"),
    ]
    LISTING_GENDER_CHOICES = [
        ("COED", "Co-ed"),
        ("BOYS", "Boys"),
        ("GIRLS", "Girls"),
    ]
    LISTING_ORDERING_CHOICES = [
        ("", "Default"),
        ("-review_count", "Most reviewed"),
        ("-average_rating", "Highest rated"),
        ("-is_featured", "Featured first"),
        ("annual_fee", "Lowest annual fee"),
        ("-annual_fee", "Highest annual fee"),
    ]

    seo_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    path = models.CharField(max_length=500, unique=True)
    title = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    keywords = models.CharField(max_length=500, blank=True)
    canonical_url = models.URLField(blank=True)
    robots = models.CharField(max_length=100, default="index,follow")
    sitemap_include = models.BooleanField(default=True)
    open_graph = models.JSONField(default=dict, blank=True)
    twitter_card = models.JSONField(default=dict, blank=True)
    structured_data = models.JSONField(default=dict, blank=True)
    listing_category = models.CharField(
        max_length=32,
        choices=LISTING_CATEGORY_CHOICES,
        blank=True,
    )
    listing_board = models.ForeignKey(
        "schools.Board",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    listing_gender = models.CharField(
        max_length=10,
        choices=LISTING_GENDER_CHOICES,
        blank=True,
    )
    listing_academic_year = models.ForeignKey(
        "fees.AcademicYear",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    listing_ordering = models.CharField(
        max_length=24,
        choices=LISTING_ORDERING_CHOICES,
        blank=True,
    )
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        previous_path = None
        if self.pk:
            previous_path = (
                SEOSettings.objects.filter(pk=self.pk)
                .values_list("path", flat=True)
                .first()
            )
        super().save(*args, **kwargs)
        if previous_path and previous_path != self.path:
            RedirectRule.objects.update_or_create(
                source_path=previous_path,
                defaults={
                    "destination_path": self.path,
                    "status_code": 301,
                    "enabled": True,
                },
            )


class RedirectRule(models.Model):
    redirect_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source_path = models.CharField(max_length=500, unique=True)
    destination_path = models.CharField(max_length=500)
    status_code = models.PositiveSmallIntegerField(default=301)
    enabled = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)


class EmailTemplate(PublishableModel):
    template_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    key = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=160)
    subject = models.CharField(max_length=300)
    sender_name = models.CharField(max_length=160, blank=True)
    sender_email = models.EmailField(blank=True)
    reply_to = models.EmailField(blank=True)
    recipient_override = models.EmailField(
        blank=True,
        help_text="Optional fixed recipient. Leave blank to use the normal parent, school, or platform recipient routing.",
    )
    html_content = models.TextField(blank=True)
    text_content = models.TextField(blank=True)
    variables = models.JSONField(default=list, blank=True)


class Announcement(PublishableModel):
    announcement_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200)
    message = models.TextField()
    link_url = models.CharField(max_length=500, blank=True)
    link_label = models.CharField(max_length=100, blank=True)
    tone = models.CharField(max_length=40, default="info")
    dismissible = models.BooleanField(default=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)


class ContentVersion(models.Model):
    version_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    content_type = models.CharField(max_length=100)
    object_id = models.CharField(max_length=100)
    label = models.CharField(max_length=200, blank=True)
    snapshot = models.JSONField(default=dict)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["content_type", "object_id"])]


class AuditLog(models.Model):
    audit_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=100)
    content_type = models.CharField(max_length=100)
    object_id = models.CharField(max_length=100, blank=True)
    changes = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class HomepageBanner(PublishableModel):
    PLACEMENT_CHOICES = [
        ("HOME", "Homepage"),
        ("LISTING", "School listings"),
        ("CITY", "City pages"),
        ("STATE", "State pages"),
        ("DETAIL", "School detail pages"),
    ]

    banner_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    banner_number = models.PositiveIntegerField(unique=True)
    name = models.CharField(max_length=160)
    placement = models.CharField(max_length=20, choices=PLACEMENT_CHOICES, default="HOME", db_index=True)
    heading = models.CharField(max_length=120, blank=True)
    subheading = models.CharField(max_length=180, blank=True)
    description = models.TextField(blank=True)
    desktop_image = models.ImageField(upload_to="website/banners/", blank=True)
    mobile_image = models.ImageField(upload_to="website/banners/", blank=True)
    background_image = models.ImageField(upload_to="website/banners/", blank=True)
    alt_text = models.CharField(max_length=180, blank=True)
    cta_text = models.CharField(max_length=40, blank=True)
    cta_url = models.CharField(max_length=500, blank=True)
    secondary_cta_text = models.CharField(max_length=40, blank=True)
    secondary_cta_url = models.CharField(max_length=500, blank=True)
    display_order = models.PositiveIntegerField(default=0)
    enabled = models.BooleanField(default=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    audience = models.CharField(max_length=40, default="ALL")

    class Meta:
        ordering = ["display_order", "banner_number"]
        verbose_name = "Homepage banner"
        verbose_name_plural = "Homepage banners"

    def __str__(self):
        return f"Banner {self.banner_number}: {self.name}"


class ManagedText(PublishableModel):
    TYPE_TEXT = "TEXT"
    TYPE_COLOR = "COLOR"
    TYPE_CHOICES = [(TYPE_TEXT, "Text"), (TYPE_COLOR, "Colour")]

    text_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    key = models.CharField(max_length=120, unique=True)
    label = models.CharField(max_length=160)
    group = models.CharField(max_length=80, default="Homepage")
    field_type = models.CharField(max_length=10, choices=TYPE_CHOICES, default=TYPE_TEXT)
    default_value = models.TextField(blank=True)
    value = models.TextField(blank=True, help_text="Override. Leave blank to use the default.")
    max_characters = models.PositiveSmallIntegerField(default=80, editable=False)
    floor = models.PositiveSmallIntegerField(default=20, editable=False)
    ceiling = models.PositiveSmallIntegerField(default=160, editable=False)

    class Meta:
        ordering = ["group", "label"]
        verbose_name = "Frontend text"
        verbose_name_plural = "Frontend text and character limits"

    def clean(self):
        from .services import validate_managed_text
        validate_managed_text(self)

    def save(self, *args, **kwargs):
        from .text_registry import TEXT_REGISTRY
        spec = TEXT_REGISTRY.get(self.key)
        if spec:
            self.label = spec.label
            self.group = spec.group
            self.field_type = spec.field_type
            self.max_characters = spec.limit
            if not self.default_value:
                self.default_value = spec.default
        super().save(*args, **kwargs)

    def __str__(self):
        return self.label


class InstitutionCategoryConfig(models.Model):
    category_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    category_key = models.CharField(max_length=40, unique=True)
    school_type_codes = models.JSONField(default=list, blank=True)
    display_name = models.CharField(max_length=80)
    title = models.CharField(max_length=120, blank=True)
    description = models.TextField(blank=True)
    heading = models.CharField(max_length=120, blank=True)
    subtitle = models.CharField(max_length=180, blank=True)
    seo_title = models.CharField(max_length=180, blank=True)
    meta_description = models.CharField(max_length=300, blank=True)
    canonical_path = models.CharField(max_length=300, blank=True)
    profile_url_pattern = models.CharField(
        max_length=500,
        blank=True,
        help_text="Optional school-profile route for this category. Use {country}, {state}, {city}, and {slug}.",
    )
    listing_slug = models.SlugField(
        max_length=48,
        blank=True,
        help_text="Trailing URL segment for this category on place and directory listings (e.g. boarding-schools or schools).",
    )
    contact_phone = models.CharField(max_length=40, blank=True)
    contact_call_label = models.CharField(
        max_length=80,
        blank=True,
        default="Call for Admission",
        help_text='Shown before the phone number (max 40 characters on save).',
    )
    whatsapp_number = models.CharField(max_length=40, blank=True)
    enquiry_email = models.EmailField(blank=True)
    cta_text = models.CharField(max_length=40, blank=True)
    cta_url = models.CharField(max_length=500, blank=True)
    is_active = models.BooleanField(default=True)
    show_contact = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["display_order", "display_name"]
        verbose_name = "Institution category"
        verbose_name_plural = "Institution categories"

    def __str__(self):
        return self.display_name

    @transaction.atomic
    def save(self, *args, **kwargs):
        from .services import (
            default_listing_slug_for_category,
            render_url_pattern,
            validate_category_profile_pattern,
            validate_listing_slug,
        )

        previous_slug = None
        previous_profile_pattern = ""
        if self.pk:
            previous = InstitutionCategoryConfig.objects.filter(pk=self.pk).values(
                "listing_slug",
                "profile_url_pattern",
            ).first()
            if previous:
                previous_slug = previous["listing_slug"]
                previous_profile_pattern = previous["profile_url_pattern"]
        if not self.listing_slug:
            self.listing_slug = default_listing_slug_for_category(self.category_key)
        self.listing_slug = validate_listing_slug(self.listing_slug, self.category_key)
        if self.profile_url_pattern:
            self.profile_url_pattern = validate_category_profile_pattern(
                self.profile_url_pattern,
                category_key=self.category_key,
                listing_slug=self.listing_slug,
                exclude_id=self.pk,
            )
        super().save(*args, **kwargs)
        if previous_slug and previous_slug != self.listing_slug:
            RedirectRule.objects.update_or_create(
                source_path=f"/schools/{previous_slug}/",
                defaults={
                    "destination_path": f"/schools/{self.listing_slug}/",
                    "status_code": 301,
                    "enabled": True,
                },
            )
        if previous_profile_pattern and self.profile_url_pattern and (
            previous_profile_pattern != self.profile_url_pattern
            or previous_slug != self.listing_slug
        ):
            source = render_url_pattern(
                previous_profile_pattern,
                {"category": previous_slug},
            )
            destination = render_url_pattern(
                self.profile_url_pattern,
                {"category": self.listing_slug},
            )
            if source != destination:
                RedirectRule.objects.update_or_create(
                    source_path=source,
                    defaults={
                        "destination_path": destination,
                        "status_code": 301,
                        "enabled": True,
                    },
                )


class InstitutionSEOOverride(models.Model):
    """Super-admin SEO overrides for individual school profiles (does not replace school data)."""

    override_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.OneToOneField(
        "schools.School",
        on_delete=models.CASCADE,
        related_name="cms_seo_override",
    )
    seo_title = models.CharField(max_length=200, blank=True)
    meta_description = models.TextField(blank=True)
    canonical_path = models.CharField(
        max_length=500,
        blank=True,
        help_text="Relative path such as /india/uttarakhand/dehradun/example-school/",
    )
    robots = models.CharField(max_length=100, blank=True)
    open_graph = models.JSONField(default=dict, blank=True)
    twitter_card = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Institution SEO override"
        verbose_name_plural = "Institution SEO overrides"

    def __str__(self):
        return f"SEO override for {self.school_id}"


class SocialProfile(models.Model):
    profile_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    platform = models.CharField(max_length=40)
    url = models.URLField()
    icon = models.CharField(max_length=40, default="link")
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    open_in_new_tab = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "platform"]
        verbose_name = "Social link"
        verbose_name_plural = "Social links"

    def __str__(self):
        return self.platform


class UrlTemplate(models.Model):
    template_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    key = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=160)
    pattern = models.CharField(
        max_length=500,
        help_text="Edit the route path using this template's documented placeholders.",
    )
    notes = models.TextField(blank=True)
    applicable = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "URL template"
        verbose_name_plural = "URL templates"

    def clean(self):
        from .services import SUPPORTED_URL_PATTERNS
        from .services import validate_url_pattern

        if not self.applicable:
            return
        if self.key not in SUPPORTED_URL_PATTERNS:
            raise ValidationError({"key": "This URL template has no active frontend route handler."})
        try:
            self.pattern = validate_url_pattern(
                self.key,
                self.pattern,
                exclude_id=self.pk,
            )
        except DRFValidationError as error:
            raise ValidationError({"pattern": str(error.detail)}) from error

    @transaction.atomic
    def save(self, *args, **kwargs):
        previous = None
        if self.pk:
            previous = type(self).objects.filter(pk=self.pk).values_list("pattern", flat=True).first()
        super().save(*args, **kwargs)
        if previous and previous != self.pattern and self.applicable:
            RedirectRule.objects.update_or_create(
                source_path=previous,
                defaults={
                    "destination_path": self.pattern,
                    "status_code": 301,
                    "enabled": True,
                },
            )

    def __str__(self):
        return f"{self.name}: {self.pattern}"


class EmailTemplateVersion(models.Model):
    version_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    template = models.ForeignKey(EmailTemplate, on_delete=models.CASCADE, related_name="versions")
    subject = models.CharField(max_length=300)
    html_content = models.TextField(blank=True)
    text_content = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
