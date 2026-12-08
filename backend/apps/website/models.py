import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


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
    website_url = models.URLField(blank=True)
    support_email = models.EmailField(blank=True)
    support_phone = models.CharField(max_length=40, blank=True)
    contact_address = models.TextField(blank=True)
    default_country = models.CharField(max_length=80, default="India")
    default_currency = models.CharField(max_length=10, default="INR")
    timezone = models.CharField(max_length=80, default="Asia/Kolkata")
    maintenance_mode = models.BooleanField(default=False)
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
    social_sharing_image = models.ImageField(upload_to="website/media/", blank=True)
    placeholder_image = models.ImageField(upload_to="website/media/", blank=True)
    primary_color = models.CharField(max_length=20, default="#0f3d2e")
    secondary_color = models.CharField(max_length=20, default="#17456b")
    accent_color = models.CharField(max_length=20, default="#c5a24a")
    background_color = models.CharField(max_length=20, default="#ffffff")
    font_family = models.CharField(max_length=160, default="Inter")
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

    def save(self, *args, **kwargs):
        if self.is_homepage:
            WebsitePage.objects.exclude(pk=self.pk).update(is_homepage=False)
        super().save(*args, **kwargs)


class PageSection(PublishableModel):
    section_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    page = models.ForeignKey(WebsitePage, on_delete=models.CASCADE, related_name="sections")
    section_type = models.CharField(max_length=80)
    title = models.CharField(max_length=240, blank=True)
    subtitle = models.CharField(max_length=500, blank=True)
    content = models.JSONField(default=dict, blank=True)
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
    updated_at = models.DateTimeField(auto_now=True)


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
