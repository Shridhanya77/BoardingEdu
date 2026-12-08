from django.contrib import admin
from django.utils import timezone

from .models import (
    Announcement, AuditLog, BrandingSettings, ContentVersion, EmailTemplate,
    FooterSettings, LegalDocument, MediaAsset, NavigationItem, NavigationMenu,
    PageSection, RedirectRule, SEOSettings, SiteSettings, WebsitePage,
)


class SuperAdminOnlyMixin:
    def has_module_permission(self, request):
        return bool(request.user.is_active and (
            request.user.is_superuser or getattr(request.user, "role", None) == "SUPER_ADMIN"
        ))

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_change_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return self.has_module_permission(request)

    def has_delete_permission(self, request, obj=None):
        return self.has_module_permission(request)


@admin.register(SiteSettings)
class SiteSettingsAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("website_name", "website_url", "maintenance_mode", "updated_at")
    fieldsets = (
        ("Website", {"fields": ("website_name", "website_url", "timezone", "default_country", "default_currency")}),
        ("Contact", {"fields": ("support_email", "support_phone", "contact_address", "social_urls")}),
        ("Availability", {"fields": ("maintenance_mode", "registration_enabled", "enquiry_enabled", "default_pagination")}),
        ("Integrations", {"fields": ("announcement_bar", "cookie_consent", "analytics", "feature_toggles")}),
    )


@admin.register(BrandingSettings)
class BrandingSettingsAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("brand_name", "primary_color", "accent_color", "updated_at")


@admin.register(FooterSettings)
class FooterSettingsAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("copyright_text", "email", "phone")


class PageSectionInline(admin.TabularInline):
    model = PageSection
    extra = 0
    fields = ("sort_order", "enabled", "section_type", "title", "status", "published_at")


@admin.register(WebsitePage)
class WebsitePageAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("title", "slug", "status", "is_homepage", "updated_at")
    list_filter = ("status", "is_homepage", "page_type")
    search_fields = ("title", "slug", "description")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [PageSectionInline]
    actions = ["publish_selected", "unpublish_selected"]

    @admin.action(description="Publish selected pages")
    def publish_selected(self, request, queryset):
        queryset.update(status="PUBLISHED", published_at=timezone.now(), updated_by=request.user)

    @admin.action(description="Unpublish selected pages")
    def unpublish_selected(self, request, queryset):
        queryset.update(status="DRAFT", updated_by=request.user)


@admin.register(PageSection)
class PageSectionAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("title", "section_type", "page", "sort_order", "enabled", "status")
    list_filter = ("section_type", "enabled", "status")
    search_fields = ("title", "subtitle")


class NavigationItemInline(admin.TabularInline):
    model = NavigationItem
    extra = 0
    fields = ("sort_order", "enabled", "label", "url", "external", "open_in_new_tab", "parent")


@admin.register(NavigationMenu)
class NavigationMenuAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("name", "key", "enabled", "updated_at")
    inlines = [NavigationItemInline]


@admin.register(LegalDocument)
class LegalDocumentAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("title", "document_type", "status", "effective_date", "updated_at")
    list_filter = ("document_type", "status")
    search_fields = ("title", "slug", "content")
    prepopulated_fields = {"slug": ("title",)}


@admin.register(MediaAsset)
class MediaAssetAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("title", "folder", "category", "mime_type", "size_bytes", "created_at")
    list_filter = ("folder", "category")
    search_fields = ("title", "alt_text", "description")


@admin.register(SEOSettings)
class SEOSettingsAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("path", "title", "robots", "sitemap_include", "updated_at")
    search_fields = ("path", "title", "description")


@admin.register(RedirectRule)
class RedirectRuleAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("source_path", "destination_path", "status_code", "enabled")
    list_filter = ("enabled", "status_code")


@admin.register(EmailTemplate)
class EmailTemplateAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("name", "key", "subject", "status", "updated_at")
    list_filter = ("status",)
    search_fields = ("name", "key", "subject")


@admin.register(Announcement)
class AnnouncementAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("title", "status", "tone", "starts_at", "ends_at", "updated_at")
    list_filter = ("status", "tone", "dismissible")


@admin.register(ContentVersion)
class ContentVersionAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("content_type", "object_id", "label", "created_by", "created_at")
    list_filter = ("content_type",)


@admin.register(AuditLog)
class AuditLogAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("action", "content_type", "object_id", "actor", "created_at")
    list_filter = ("action", "content_type")
    search_fields = ("object_id", "actor__username")
