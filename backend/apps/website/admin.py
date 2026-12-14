from urllib.parse import urlsplit

from django import forms
from django.contrib import admin
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html, format_html_join

from .forms import ManagedTextAdminForm
from .institution_forms import InstitutionCategoryAdminForm
from .institution_seo_forms import InstitutionSEOOverrideAdminForm
from .models import (
    Announcement, AuditLog, BrandingSettings, ContentVersion, EmailTemplate,
    EmailTemplateVersion, FooterSettings, HomepageBanner, InstitutionCategoryConfig, InstitutionSEOOverride,
    LegalDocument, ManagedText, MediaAsset, NavigationItem, NavigationMenu,
    PageSection, RedirectRule, SEOSettings, SiteSettings, SocialProfile, UrlTemplate,
    WebsitePage,
)


class SuperAdminOnlyMixin:
    def get_list_display(self, request):
        display = list(super().get_list_display(request))
        if "row_edit_link" not in display:
            display.append("row_edit_link")
        return display

    def get_list_display_links(self, request, list_display):
        return ()

    @admin.display(description="Actions")
    def row_edit_link(self, obj):
        if obj is None:
            return ""
        url = reverse(
            f"admin:{obj._meta.app_label}_{obj._meta.model_name}_change",
            args=(obj.pk,),
        )
        return format_html('<a href="{}">Edit</a>', url)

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
        ("Basic site", {"fields": (
            "website_name", "tagline", "description", "primary_domain", "website_url",
            "canonical_url", "frontend_base_url", "default_language", "default_country",
            "default_currency", "timezone",
        )}),
        ("Copyright", {"fields": ("copyright_text", "copyright_year_mode", "copyright_year")}),
        ("Contact", {"fields": (
            "contact_email", "support_email", "support_phone", "whatsapp_number",
            "contact_address", "show_contact_strip", "social_urls",
        )}),
        ("Availability", {"fields": (
            "maintenance_mode", "maintenance_message", "registration_enabled",
            "enquiry_enabled", "default_pagination",
        )}),
        ("Advanced", {"fields": ("announcement_bar", "cookie_consent", "analytics", "feature_toggles")}),
    )


@admin.register(BrandingSettings)
class BrandingSettingsAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("brand_name", "primary_color", "accent_color", "updated_at")
    readonly_fields = ("current_logo_previews",)
    fieldsets = (
        ("Brand identity", {"fields": ("brand_name", "tagline", "description", "logo_alt", "current_logo_previews")}),
        ("Logos and icons", {"fields": (
            "main_logo", "header_logo", "footer_logo", "mobile_logo", "dark_logo",
            "light_logo", "favicon", "apple_touch_icon", "admin_logo",
        )}),
        ("Images", {"fields": ("social_sharing_image", "open_graph_image", "placeholder_image")}),
        ("Colours and style", {"fields": (
            "primary_color", "secondary_color", "accent_color", "background_color",
            "surface_color", "text_color", "heading_color", "link_color", "border_color",
            "nav_background", "nav_text", "footer_background", "footer_text",
            "button_background", "button_text", "button_radius", "font_family", "heading_font",
        )}),
    )

    @admin.display(description="Current logos")
    def current_logo_previews(self, obj):
        if obj is None:
            return "Save the settings after uploading to see the current logo previews."
        images = [
            (label, getattr(obj, field), obj.logo_alt or label)
            for label, field in (
                ("Main logo", "main_logo"),
                ("Header logo", "header_logo"),
                ("Footer logo", "footer_logo"),
                ("Mobile logo", "mobile_logo"),
            )
            if getattr(obj, field)
        ]
        if not images:
            return "No logos uploaded yet."
        return format_html_join(
            "",
            '<div style="display:inline-block;margin:0 20px 12px 0;vertical-align:top">'
            "<strong>{}</strong><br><img src=\"{}\" alt=\"{}\" "
            'style="max-width:180px;max-height:80px;object-fit:contain"></div>',
            ((label, image.url, alt) for label, image, alt in images),
        )


@admin.register(FooterSettings)
class FooterSettingsAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("copyright_text", "email", "phone")


class PageSectionInline(admin.TabularInline):
    model = PageSection
    extra = 0
    fields = (
        "sort_order", "enabled", "section_type", "title", "subtitle", "content",
        "background_color", "background_image", "status", "publish_at", "published_at",
    )
    classes = ("collapse",)


@admin.register(WebsitePage)
class WebsitePageAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("title", "slug", "url_pattern", "status", "is_homepage", "updated_at")
    list_filter = ("status", "is_homepage", "page_type")
    search_fields = ("title", "slug", "description")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [PageSectionInline]
    readonly_fields = ("live_preview_link",)
    fieldsets = (
        ("Page", {"fields": (
            "title", "slug", "url_pattern", "page_type", "description", "is_homepage",
        )}),
        ("Publication", {"fields": ("status", "publish_at", "published_at")}),
        ("Search and sharing", {"fields": (
            "seo_title", "seo_description", "seo_keywords", "canonical_url", "robots",
            "sitemap_include", "structured_data", "open_graph", "twitter_card",
        )}),
        ("Preview", {"fields": ("live_preview_link",), "description": "Publish the page, then open the live frontend to verify changes."}),
    )
    actions = ["publish_selected", "unpublish_selected"]

    @admin.display(description="Live preview")
    def live_preview_link(self, obj):
        if obj is None or not obj.slug:
            return "Save the page to generate a preview link."
        from django.utils.html import format_html
        from .models import SiteSettings

        from .services import build_live_preview_url

        path = obj.url_pattern.replace("{slug}", obj.slug) if obj.url_pattern else ""
        if not path:
            return "Set a public URL pattern before opening the live preview."
        url = build_live_preview_url(path, cms_section=obj.slug)
        if not url:
            return "Set Site settings → Frontend base URL (or PUBLIC_FRONTEND_URL) to your deployed website."
        return format_html(
            '<a href="{}" target="_blank" rel="noopener">Open deployed preview</a>'
            "<p><small>Highlights page content when <code>?cms_section=</code> is supported on the live site.</small></p>",
            url,
        )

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
    class Form(forms.ModelForm):
        class Meta:
            model = SEOSettings
            fields = "__all__"

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.fields["path"].label = "Public URL path"
            self.fields["path"].help_text = (
                "Enter the public URL for this page, e.g. "
                "/best-boys-boarding-schools-2026-27/."
            )
            self.fields["title"].label = "Meta title"
            self.fields["description"].label = "Meta description"
            self.fields["keywords"].label = "Meta keywords"

        def clean(self):
            cleaned_data = super().clean()
            listing_category = cleaned_data.get("listing_category")
            listing_filters = (
                cleaned_data.get("listing_board"),
                cleaned_data.get("listing_gender"),
                cleaned_data.get("listing_academic_year"),
                cleaned_data.get("listing_ordering"),
            )
            path = (cleaned_data.get("path") or "").strip()
            if listing_category:
                parts = urlsplit(path)
                if (
                    parts.scheme
                    or parts.netloc
                    or parts.query
                    or parts.fragment
                ):
                    self.add_error(
                        "path",
                        "Enter a site-relative URL path without a query string or fragment.",
                    )
                elif not path.strip("/"):
                    self.add_error("path", "A listing page needs its own URL path.")
                else:
                    cleaned_data["path"] = f"/{path.strip('/')}/"
            elif any(listing_filters):
                self.add_error(
                    "listing_category",
                    "Choose a listing category before setting listing filters.",
                )
            return cleaned_data

    form = Form
    list_display = (
        "path",
        "title",
        "listing_category",
        "listing_board",
        "listing_gender",
        "listing_academic_year",
        "robots",
        "sitemap_include",
        "updated_at",
    )
    list_filter = (
        "listing_category",
        "listing_board",
        "listing_gender",
        "listing_academic_year",
        "robots",
        "sitemap_include",
    )
    search_fields = ("path", "title", "description")
    autocomplete_fields = ("listing_board", "listing_academic_year")
    readonly_fields = ("listing_live_preview_link", "updated_at")
    fieldsets = (
        (
            "Public URL and metadata",
            {
                "fields": (
                    "path",
                    "listing_live_preview_link",
                    "title",
                    "description",
                    "keywords",
                    "canonical_url",
                    "robots",
                    "sitemap_include",
                ),
            },
        ),
        (
            "School listing filters",
            {
                "fields": (
                    "listing_category",
                    "listing_board",
                    "listing_gender",
                    "listing_academic_year",
                    "listing_ordering",
                ),
                "description": (
                    "Optional targeting turns this URL into a school listing page. "
                    "Choose a category, then optionally narrow by board, gender, or "
                    "academic year. Use the URL field above to choose the public slug, "
                    "for example /best-boys-boarding-schools-2026-27/. Changing a "
                    "saved URL creates a permanent redirect."
                ),
            },
        ),
        (
            "Social sharing and structured data",
            {"fields": ("open_graph", "twitter_card", "structured_data")},
        ),
        ("Updated", {"fields": ("updated_at",)}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            "listing_board",
            "listing_academic_year",
        )

    @admin.display(description="Live listing preview")
    def listing_live_preview_link(self, obj):
        if obj is None or not obj.path:
            return "Save this listing URL to create a live preview."
        from django.utils.html import format_html
        from .services import build_live_preview_url

        url = build_live_preview_url(obj.path)
        if not url:
            return "Set Site settings → Frontend base URL (or PUBLIC_FRONTEND_URL)."
        return format_html(
            '<a href="{}" target="_blank" rel="noopener">Open live listing</a>',
            url,
        )

    def save_model(self, request, obj, form, change):
        if obj.listing_category:
            path = obj.path.strip()
            if not path.startswith("/"):
                path = f"/{path}"
            if not path.endswith("/"):
                path = f"{path}/"
            obj.path = path
        super().save_model(request, obj, form, change)


@admin.register(RedirectRule)
class RedirectRuleAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("source_path", "destination_path", "status_code", "enabled")
    list_filter = ("enabled", "status_code")


@admin.register(EmailTemplate)
class EmailTemplateAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("name", "key", "subject", "status", "updated_at")
    list_filter = ("status",)
    search_fields = ("name", "key", "subject")
    readonly_fields = ("key", "template_variables")
    fieldsets = (
        ("Template", {
            "fields": (
                "key", "name", "subject", "template_variables",
            ),
        }),
        ("Sender and recipients", {
            "fields": (
                "sender_name", "sender_email", "reply_to", "recipient_override",
            ),
            "description": (
                "Recipient override is for operational/admin routing. "
                "Leave it blank for normal parent, school, or platform delivery. "
                "Do not set a fixed override for OTP or password-reset templates."
            ),
        }),
        ("Content", {
            "fields": ("html_content", "text_content", "variables"),
            "description": (
                "Edit the subject and message content for this email type. HTML must be a body fragment, "
                "not a complete document. Transactional emails keep the shared BoardingEdu logo, footer, "
                "and action button; OTP emails use the account-security layout. Use only the variables "
                "listed above. Publish the template for it to be used."
            ),
        }),
        ("Publication", {
            "fields": ("status", "publish_at", "published_at"),
        }),
    )

    @admin.display(description="Available variables")
    def template_variables(self, obj):
        if not obj:
            return ""
        return ", ".join("{" + str(value) + "}" for value in (obj.variables or [])) or "No variables"


@admin.register(Announcement)
class AnnouncementAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("title", "status", "tone", "starts_at", "ends_at", "updated_at")
    list_filter = ("status", "tone", "dismissible")


@admin.register(ContentVersion)
class ContentVersionAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("content_type", "object_id", "label", "created_by", "created_at")
    list_filter = ("content_type",)
    readonly_fields = ("restore_help",)

    @admin.display(description="Rollback")
    def restore_help(self, obj):
        if obj is None:
            return "Versions are created when super admins publish CMS changes."
        return (
            "To roll back a page, use POST /api/website/pages/<slug>/restore/ with "
            '{"version_id": "%s"} as a super admin.' % obj.version_id
        )


@admin.register(AuditLog)
class AuditLogAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("action", "content_type", "object_id", "actor", "created_at")
    list_filter = ("action", "content_type")
    search_fields = ("object_id", "actor__username")


@admin.register(HomepageBanner)
class HomepageBannerAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("banner_number", "name", "placement", "display_order", "enabled", "status", "starts_at", "ends_at")
    list_editable = ("display_order", "enabled")
    list_filter = ("placement", "status", "enabled", "audience")
    search_fields = ("name", "heading", "subheading")
    ordering = ("display_order", "banner_number")
    readonly_fields = ("current_image_previews",)
    fieldsets = (
        ("Banner", {"fields": ("banner_number", "name", "placement", "heading", "subheading", "description", "alt_text", "audience")}),
        ("Images", {"fields": ("current_image_previews", "desktop_image", "mobile_image", "background_image"), "description": "Use PNG or WEBP. Wide desktop images work best around 1600×700."}),
        ("Buttons", {"fields": ("cta_text", "cta_url", "secondary_cta_text", "secondary_cta_url")}),
        ("Visibility", {"fields": ("display_order", "enabled", "status", "publish_at", "starts_at", "ends_at")}),
    )

    @admin.display(description="Current banner images")
    def current_image_previews(self, obj):
        if obj is None:
            return "Save the banner after uploading to see the current image previews."
        images = [
            (label, getattr(obj, field))
            for label, field in (
                ("Desktop", "desktop_image"),
                ("Mobile", "mobile_image"),
                ("Background", "background_image"),
            )
            if getattr(obj, field)
        ]
        if not images:
            return "No banner images uploaded yet."
        return format_html_join(
            "",
            '<div style="display:inline-block;margin:0 20px 12px 0;vertical-align:top">'
            "<strong>{}</strong><br><img src=\"{}\" alt=\"\" "
            'style="max-width:240px;max-height:100px;object-fit:contain"></div>',
            ((label, image.url) for label, image in images),
        )


@admin.register(ManagedText)
class ManagedTextAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    form = ManagedTextAdminForm
    list_display = ("label", "group", "effective_preview", "max_characters", "status")
    list_filter = ("group", "status", "field_type")
    search_fields = ("label", "key", "value", "default_value")
    readonly_fields = (
        "key", "label", "group", "field_type", "default_value", "max_characters",
        "floor", "ceiling", "character_count", "effective_preview", "live_preview_link",
    )
    fields = (
        "label", "group", "key", "field_type", "default_value", "value",
        "max_characters", "character_count", "effective_preview", "live_preview_link", "status",
    )
    actions = ("clear_selected_overrides",)

    class Media:
        js = ("website/admin_managed_text.js",)

    @admin.display(description="Effective value")
    def effective_preview(self, obj):
        from .text_registry import effective_managed_text
        if obj is None:
            return ""
        return effective_managed_text(obj)

    @admin.display(description="Live preview")
    def live_preview_link(self, obj):
        if obj is None or not obj.key:
            return "Save the token to generate a preview link."
        from django.utils.html import format_html
        from .services import build_live_preview_url, preview_path_for_managed_text_key

        path = preview_path_for_managed_text_key(obj.key)
        url = build_live_preview_url(path, cms_focus=obj.key)
        if not url:
            return "Set Site settings → Frontend base URL (or PUBLIC_FRONTEND_URL) to your deployed website."
        return format_html(
            '<a href="{}" target="_blank" rel="noopener">Open deployed preview (highlights this text)</a><br>'
            '<code style="word-break:break-all">{}</code>',
            url,
            url,
        )

    @admin.display(description="Character count")
    def character_count(self, obj):
        if obj is None or not getattr(obj, "max_characters", None):
            return ""
        used = len((obj.value or "").strip())
        remaining = max(obj.max_characters - used, 0)
        return f"{used} / {obj.max_characters} · {remaining} remaining"

    @admin.action(description="Clear override (restore default)")
    def clear_selected_overrides(self, request, queryset):
        queryset.update(value="")


@admin.register(InstitutionSEOOverride)
class InstitutionSEOOverrideAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    form = InstitutionSEOOverrideAdminForm
    list_display = ("school", "seo_title", "canonical_path", "updated_at")
    list_filter = ("robots",)
    search_fields = ("school__school_name", "school__slug", "seo_title", "canonical_path")
    autocomplete_fields = ("school",)
    readonly_fields = (
        "url_template_pattern",
        "url_placeholder_reference",
        "profile_url_preview",
        "profile_live_preview_link",
    )
    fieldsets = (
        ("School", {"fields": ("school",)}),
        (
            "Profile URL",
            {
                "fields": (
                    "url_template_pattern",
                    "url_placeholder_reference",
                    "profile_slug",
                    "profile_url_preview",
                    "profile_live_preview_link",
                ),
                "description": (
                    "Profile URLs follow the active school detail template. Only change the "
                    "{slug} segment here unless you set a full canonical path override below. "
                    "Listing pages use {listing_slug} from each institution category’s URLs settings."
                ),
            },
        ),
        ("Search and sharing", {"fields": (
            "seo_title", "meta_description", "canonical_path", "robots",
            "open_graph", "twitter_card",
        )}),
    )

    class Media:
        js = ("website/admin_managed_text.js",)

    @admin.display(description="Active URL template")
    def url_template_pattern(self, obj):
        from .services import active_school_detail_pattern

        return active_school_detail_pattern()

    @admin.display(description="Predefined placeholders")
    def url_placeholder_reference(self, obj):
        from django.utils.html import format_html
        from .services import url_placeholder_help_html

        return format_html(
            "{}<p style=\"margin:0.75rem 0 0;\"><strong>Related listing tokens:</strong> "
            "<code>{}</code>, <code>{}</code>, <code>{}</code>, "
            "<code>{}</code>, <code>{}</code> — configured per category and geography.</p>",
            url_placeholder_help_html("school_detail"),
            "{listing_slug}",
            "{country}",
            "{state}",
            "{city}",
            "{locality}",
        )

    @admin.display(description="Resolved profile URL")
    def profile_url_preview(self, obj):
        if obj is None or not getattr(obj, "school_id", None):
            return "Save and select a school first."
        from .services import school_profile_path_for_school

        return school_profile_path_for_school(obj.school)

    @admin.display(description="Deployed preview")
    def profile_live_preview_link(self, obj):
        if obj is None or not getattr(obj, "school_id", None):
            return "Save and select a school first."
        from django.utils.html import format_html
        from .services import build_live_preview_url, school_profile_path_for_school

        path = school_profile_path_for_school(obj.school)
        url = build_live_preview_url(path)
        if not url:
            return "Set Site settings → Frontend base URL (or PUBLIC_FRONTEND_URL)."
        return format_html(
            '<a href="{}" target="_blank" rel="noopener">Open live school profile</a>',
            url,
        )


@admin.register(InstitutionCategoryConfig)
class InstitutionCategoryConfigAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    form = InstitutionCategoryAdminForm
    list_display = ("display_name", "category_key", "contact_call_label", "contact_phone", "is_active", "display_order")
    search_fields = ("display_name", "category_key", "contact_phone", "contact_call_label")
    readonly_fields = (
        "category_key",
        "school_type_codes",
        "listing_url_placeholder_reference",
        "contact_strip_preview_link",
    )
    fieldsets = (
        (
            "URLs",
            {
                "fields": (
                    "listing_url_placeholder_reference",
                    "listing_slug",
                    "profile_url_pattern",
                    "canonical_path",
                ),
                "description": (
                    "Listing slug replaces {listing_slug} in place and directory URLs, e.g. "
                    "/india/maharashtra/pune/{listing_slug}/ or /schools/{listing_slug}/. "
                    "The profile URL pattern is scoped to this category. "
                    "Legacy slugs redirect automatically."
                ),
            },
        ),
        ("Category", {"fields": ("category_key", "school_type_codes", "display_name", "title", "heading", "subtitle", "description", "is_active", "display_order")}),
        (
            "Contact strip",
            {
                "fields": (
                    "contact_call_label",
                    "contact_phone",
                    "whatsapp_number",
                    "enquiry_email",
                    "show_contact",
                    "contact_strip_preview_link",
                ),
                "description": (
                    'The floating strip shows “{contact_call_label}: {phone}” on listing pages for this category '
                    '(e.g. change “Call for Admission” to “Contact”). Max 40 characters for the label.'
                ),
            },
        ),
        ("CTA", {"fields": ("cta_text", "cta_url")}),
        ("SEO", {"fields": ("seo_title", "meta_description")}),
    )

    class Media:
        js = ("website/admin_managed_text.js",)

    @admin.display(description="Predefined placeholders")
    def listing_url_placeholder_reference(self, obj):
        from django.utils.html import format_html
        from .services import url_placeholder_help_html

        return url_placeholder_help_html("place_listing")

    @admin.display(description="Deployed preview (contact strip)")
    def contact_strip_preview_link(self, obj):
        if obj is None or not obj.category_key:
            return "Save the category first."
        from .services import build_live_preview_url, preview_path_for_institution_category

        path = preview_path_for_institution_category(obj.category_key)
        url = build_live_preview_url(
            path,
            cms_category=obj.category_key,
            cms_category_field="contact_call_label",
        )
        if not url:
            return "Set Site settings → Frontend base URL (or PUBLIC_FRONTEND_URL) to your deployed website."
        from django.utils.html import format_html
        return format_html(
            '<a href="{}" target="_blank" rel="noopener">Open live site and highlight contact label</a>',
            url,
        )


@admin.register(SocialProfile)
class SocialProfileAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("platform", "url", "display_order", "is_active", "open_in_new_tab")
    list_editable = ("display_order", "is_active")
    search_fields = ("platform", "url")


@admin.register(UrlTemplate)
class UrlTemplateAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("name", "pattern", "applicable", "updated_at")
    readonly_fields = ("key", "preview_url", "placeholder_reference", "supported_patterns")
    fields = (
        "name",
        "key",
        "pattern",
        "supported_patterns",
        "placeholder_reference",
        "applicable",
        "notes",
        "preview_url",
    )

    @admin.display(description="Preview (sample values)")
    def preview_url(self, obj):
        from .services import preview_pattern
        return preview_pattern(obj.pattern) if obj.pattern else ""

    @admin.display(description="Patterns the site can serve")
    def supported_patterns(self, obj):
        from .services import URL_PATTERN_REQUIRED_TOKENS, URL_PATTERN_TOKENS

        if not obj or obj.key not in URL_PATTERN_TOKENS:
            return "This template key is not mapped to a live route yet."
        required = URL_PATTERN_REQUIRED_TOKENS.get(obj.key, set())
        optional = URL_PATTERN_TOKENS[obj.key] - required
        required_text = ", ".join("{" + token + "}" for token in sorted(required)) or "none"
        optional_text = ", ".join("{" + token + "}" for token in sorted(optional)) or "none"
        return (
            f"Choose any unique absolute path. Required placeholders: {required_text}. "
            f"Optional placeholders: {optional_text}."
        )

    @admin.display(description="Predefined placeholders")
    def placeholder_reference(self, obj):
        from django.utils.html import format_html
        from .services import url_placeholder_help_html

        if not obj or not obj.key:
            return ""
        return url_placeholder_help_html(obj.key)


class EmailTemplateVersionInline(admin.TabularInline):
    model = EmailTemplateVersion
    extra = 0
    can_delete = False
    readonly_fields = ("subject", "created_at", "created_by")
    fields = ("subject", "created_at", "created_by")

    def has_add_permission(self, request, obj=None):
        return False


EmailTemplateAdmin.inlines = [EmailTemplateVersionInline]
