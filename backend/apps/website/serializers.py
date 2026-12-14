from rest_framework import serializers

from .models import (
    Announcement, AuditLog, BrandingSettings, ContentVersion, EmailTemplate,
    EmailTemplateVersion, FooterSettings, HomepageBanner, InstitutionCategoryConfig,
    InstitutionSEOOverride, LegalDocument, ManagedText, MediaAsset, NavigationItem, NavigationMenu,
    PageSection, RedirectRule, SEOSettings, SiteSettings, SocialProfile, UrlTemplate,
    WebsitePage,
)
from .services import (
    normalize_public_phone, sanitize_html, validate_email_template, validate_font,
    validate_hex_color, validate_managed_text, validate_url_pattern,
)


class SingletonSerializerMixin:
    def update(self, instance, validated_data):
        for key, value in validated_data.items():
            setattr(instance, key, value)
        instance.save()
        return instance


class SiteSettingsSerializer(SingletonSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = SiteSettings
        fields = "__all__"
        read_only_fields = ["singleton_id", "updated_at"]

    def validate_support_phone(self, value):
        return normalize_public_phone(value)

    def validate_whatsapp_number(self, value):
        return normalize_public_phone(value)

    def validate_default_pagination(self, value):
        if value < 5 or value > 50:
            raise serializers.ValidationError("Pagination must stay between 5 and 50.")
        return value

    def validate(self, attrs):
        mode = attrs.get("copyright_year_mode", getattr(self.instance, "copyright_year_mode", "AUTO"))
        year = attrs.get("copyright_year", getattr(self.instance, "copyright_year", None))
        if mode == "MANUAL" and not year:
            raise serializers.ValidationError({"copyright_year": "Enter a year when manual copyright is selected."})
        return attrs


class BrandingSettingsSerializer(SingletonSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = BrandingSettings
        fields = "__all__"
        read_only_fields = ["singleton_id", "updated_at"]

    def validate_primary_color(self, value):
        return validate_hex_color(value)

    def validate_secondary_color(self, value):
        return validate_hex_color(value)

    def validate_accent_color(self, value):
        return validate_hex_color(value)

    def validate_background_color(self, value):
        return validate_hex_color(value)

    def validate_text_color(self, value):
        return validate_hex_color(value)

    def validate_font_family(self, value):
        return validate_font(value)

    def validate_heading_font(self, value):
        return validate_font(value)

    def validate_surface_color(self, value):
        return validate_hex_color(value)

    def validate_heading_color(self, value):
        return validate_hex_color(value)

    def validate_nav_background(self, value):
        return validate_hex_color(value)

    def validate_nav_text(self, value):
        return validate_hex_color(value)

    def validate_footer_background(self, value):
        return validate_hex_color(value)

    def validate_footer_text(self, value):
        return validate_hex_color(value)

    def validate_button_background(self, value):
        return validate_hex_color(value)

    def validate_button_text(self, value):
        return validate_hex_color(value)

    def validate_link_color(self, value):
        return validate_hex_color(value)

    def validate_border_color(self, value):
        return validate_hex_color(value)

    def validate_button_radius(self, value):
        if value > 24:
            raise serializers.ValidationError("Button radius must stay between 0 and 24.")
        return value


class FooterSettingsSerializer(SingletonSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = FooterSettings
        fields = "__all__"
        read_only_fields = ["singleton_id"]


class MediaAssetSerializer(serializers.ModelSerializer):
    file_url = serializers.CharField(source="file.url", read_only=True)

    class Meta:
        model = MediaAsset
        fields = [
            "media_id", "file", "file_url", "title", "alt_text", "description",
            "folder", "category", "mime_type", "size_bytes", "created_at", "updated_at",
        ]
        read_only_fields = ["media_id", "mime_type", "size_bytes", "created_at", "updated_at"]

    def validate_file(self, file):
        if getattr(file, "size", 0) > 5 * 1024 * 1024:
            raise serializers.ValidationError("Images must be 5 MB or smaller.")
        content_type = getattr(file, "content_type", "") or ""
        if content_type == "image/svg+xml" or not content_type.startswith("image/"):
            raise serializers.ValidationError("Upload a JPEG, PNG, WEBP, or GIF image.")
        return file

    def create(self, validated_data):
        file = validated_data["file"]
        validated_data["mime_type"] = getattr(file, "content_type", "") or ""
        validated_data["size_bytes"] = getattr(file, "size", 0) or 0
        return super().create(validated_data)


class PageSectionSerializer(serializers.ModelSerializer):
    background_image_url = serializers.SerializerMethodField()
    background_image_alt = serializers.SerializerMethodField()
    effective_title = serializers.SerializerMethodField()
    effective_subtitle = serializers.SerializerMethodField()
    effective_content = serializers.SerializerMethodField()
    effective_background_color = serializers.SerializerMethodField()

    class Meta:
        model = PageSection
        fields = [
            "section_id", "page", "section_type", "title", "subtitle", "content",
            "default_title", "default_subtitle", "default_content", "default_background_color",
            "background_color", "background_image", "background_image_url",
            "background_image_alt", "effective_title", "effective_subtitle",
            "effective_content", "effective_background_color",
            "sort_order", "enabled", "status", "publish_at",
            "published_at", "created_at", "updated_at", "created_by", "updated_by",
        ]
        read_only_fields = [
            "section_id", "default_title", "default_subtitle", "default_content",
            "default_background_color", "created_at", "updated_at", "created_by", "updated_by",
            "effective_title", "effective_subtitle", "effective_content", "effective_background_color",
        ]

    def get_background_image_url(self, obj):
        if not obj.background_image or not obj.background_image.file:
            return None
        url = obj.background_image.file.url
        request = self.context.get("request")
        return request.build_absolute_uri(url) if request else url

    def get_background_image_alt(self, obj):
        return obj.background_image.alt_text if obj.background_image else ""

    def validate_background_color(self, value):
        return validate_hex_color(value)

    def get_effective_title(self, obj):
        from .services import section_effective_title
        return section_effective_title(obj)

    def get_effective_subtitle(self, obj):
        from .services import section_effective_subtitle
        return section_effective_subtitle(obj)

    def get_effective_content(self, obj):
        from .services import section_effective_content
        return section_effective_content(obj)

    def get_effective_background_color(self, obj):
        from .services import section_effective_background
        return section_effective_background(obj)


class WebsitePageSerializer(serializers.ModelSerializer):
    sections = PageSectionSerializer(many=True, required=False)

    class Meta:
        model = WebsitePage
        fields = "__all__"
        read_only_fields = ["page_id", "created_at", "updated_at", "created_by", "updated_by"]

    def validate_slug(self, value):
        return value.strip().lower()

    def validate_url_pattern(self, value):
        if not value:
            return ""
        from .services import validate_cms_page_pattern

        return validate_cms_page_pattern(value, exclude_id=getattr(self.instance, "pk", None))

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        user = getattr(request, "user", None)
        is_super = bool(
            user and user.is_authenticated and (
                user.is_superuser or getattr(user, "role", None) == "SUPER_ADMIN"
            )
        )
        if not is_super:
            data["sections"] = [
                section for section in data.get("sections", [])
                if section.get("enabled") and section.get("status") == "PUBLISHED"
            ]
        return data


class NavigationItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = NavigationItem
        fields = "__all__"
        read_only_fields = ["item_id"]

    def validate_url(self, value):
        path = (value or "").strip()
        if not path:
            raise serializers.ValidationError("Enter a URL path or link.")
        if path.startswith("http://") or path.startswith("https://"):
            return path
        if not path.startswith("/"):
            path = f"/{path}"
        if len(path) > 500:
            raise serializers.ValidationError("URLs must be 500 characters or fewer.")
        return path


class NavigationMenuSerializer(serializers.ModelSerializer):
    items = NavigationItemSerializer(many=True, read_only=True)

    class Meta:
        model = NavigationMenu
        fields = ["menu_id", "key", "name", "enabled", "updated_at", "items"]
        read_only_fields = ["menu_id", "updated_at"]


class LegalDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = LegalDocument
        fields = "__all__"
        read_only_fields = ["document_id", "created_at", "updated_at", "created_by", "updated_by"]

    def validate_content(self, value):
        return sanitize_html(value)


class SEOSettingsSerializer(serializers.ModelSerializer):
    listing_board_name = serializers.SerializerMethodField()
    listing_academic_year_code = serializers.SerializerMethodField()

    class Meta:
        model = SEOSettings
        fields = "__all__"
        read_only_fields = ["seo_id", "updated_at"]

    def get_listing_board_name(self, obj):
        return obj.listing_board.board_name if obj.listing_board_id else ""

    def get_listing_academic_year_code(self, obj):
        return (
            obj.listing_academic_year.year_code
            if obj.listing_academic_year_id
            else ""
        )


class RedirectRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = RedirectRule
        fields = "__all__"
        read_only_fields = ["redirect_id", "updated_at"]


class EmailTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailTemplate
        fields = "__all__"
        read_only_fields = ["template_id", "created_at", "updated_at", "created_by", "updated_by"]

    def validate(self, attrs):
        instance = self.instance
        probe = EmailTemplate(
            key=attrs.get("key", getattr(instance, "key", "")),
            subject=attrs.get("subject", getattr(instance, "subject", "")),
            html_content=attrs.get("html_content", getattr(instance, "html_content", "")),
            text_content=attrs.get("text_content", getattr(instance, "text_content", "")),
            variables=attrs.get("variables", getattr(instance, "variables", [])),
        )
        validate_email_template(probe)
        return attrs


class HomepageBannerSerializer(serializers.ModelSerializer):
    class Meta:
        model = HomepageBanner
        fields = "__all__"
        read_only_fields = ["banner_id", "created_at", "updated_at", "created_by", "updated_by"]

    def validate(self, attrs):
        for field, limit in (("heading", 80), ("subheading", 120), ("cta_text", 32), ("secondary_cta_text", 32)):
            value = attrs.get(field, getattr(self.instance, field, ""))
            if value and len(value) > limit:
                raise serializers.ValidationError({field: f"Keep this within {limit} characters."})
        starts = attrs.get("starts_at", getattr(self.instance, "starts_at", None))
        ends = attrs.get("ends_at", getattr(self.instance, "ends_at", None))
        if starts and ends and ends < starts:
            raise serializers.ValidationError({"ends_at": "The end date must be after the start date."})
        return attrs


class ManagedTextSerializer(serializers.ModelSerializer):
    current_characters = serializers.SerializerMethodField()
    remaining_characters = serializers.SerializerMethodField()
    effective_value = serializers.SerializerMethodField()
    is_overridden = serializers.SerializerMethodField()

    class Meta:
        model = ManagedText
        fields = "__all__"
        read_only_fields = [
            "text_id", "key", "label", "group", "field_type", "default_value",
            "max_characters", "floor", "ceiling", "created_at", "updated_at",
            "created_by", "updated_by", "current_characters", "remaining_characters",
            "effective_value", "is_overridden",
        ]

    def get_current_characters(self, obj):
        return len((obj.value or "").strip())

    def get_remaining_characters(self, obj):
        from .text_registry import effective_managed_text
        text = (obj.value or "").strip()
        return max(obj.max_characters - len(text), 0)

    def get_effective_value(self, obj):
        from .text_registry import effective_managed_text
        return effective_managed_text(obj)

    def get_is_overridden(self, obj):
        from .text_registry import is_overridden
        return is_overridden(obj.default_value, obj.value)

    def validate(self, attrs):
        instance = self.instance
        if attrs.get("max_characters") is not None:
            raise serializers.ValidationError({
                "max_characters": "Character limits are fixed in application code.",
            })
        if attrs.get("default_value") is not None:
            raise serializers.ValidationError({
                "default_value": "Default values cannot be changed from the API.",
            })
        probe = ManagedText(
            key=getattr(instance, "key", attrs.get("key", "")),
            default_value=getattr(instance, "default_value", ""),
            value=attrs.get("value", getattr(instance, "value", "")),
            max_characters=getattr(instance, "max_characters", 80),
            field_type=getattr(instance, "field_type", ManagedText.TYPE_TEXT),
        )
        try:
            validate_managed_text(probe)
        except Exception as exc:
            raise serializers.ValidationError(getattr(exc, "message_dict", str(exc)))
        return attrs


class PublicManagedTextSerializer(serializers.ModelSerializer):
    value = serializers.SerializerMethodField()
    is_overridden = serializers.SerializerMethodField()

    class Meta:
        model = ManagedText
        fields = [
            "key", "label", "value", "default_value", "override_value",
            "max_characters", "field_type", "status", "is_overridden",
        ]

    override_value = serializers.CharField(source="value", read_only=True)

    def get_value(self, obj):
        from .text_registry import effective_managed_text
        return effective_managed_text(obj)

    def get_is_overridden(self, obj):
        from .text_registry import is_overridden
        return is_overridden(obj.default_value, obj.value)


class InstitutionCategoryConfigSerializer(serializers.ModelSerializer):
    tel_url = serializers.SerializerMethodField()
    whatsapp_url = serializers.SerializerMethodField()

    class Meta:
        model = InstitutionCategoryConfig
        fields = "__all__"
        read_only_fields = ["category_id", "category_key", "updated_at", "tel_url", "whatsapp_url"]

    def get_tel_url(self, obj):
        from .services import tel_href
        return tel_href(obj.contact_phone)

    def get_whatsapp_url(self, obj):
        from .services import whatsapp_href
        return whatsapp_href(obj.whatsapp_number)

    def validate_contact_phone(self, value):
        return normalize_public_phone(value)

    def validate_whatsapp_number(self, value):
        return normalize_public_phone(value)

    def validate_display_name(self, value):
        from .services import validate_institution_category_text
        return validate_institution_category_text("display_name", value)

    def validate_contact_call_label(self, value):
        from .services import validate_institution_category_text
        return validate_institution_category_text("contact_call_label", value) or "Call for Admission"

    def validate_cta_text(self, value):
        from .services import validate_institution_category_text
        return validate_institution_category_text("cta_text", value)

    def validate_heading(self, value):
        from .services import validate_institution_category_text
        return validate_institution_category_text("heading", value)

    def validate_subtitle(self, value):
        from .services import validate_institution_category_text
        return validate_institution_category_text("subtitle", value)

    def validate_listing_slug(self, value):
        from .services import validate_listing_slug

        category_key = getattr(self.instance, "category_key", None) or self.initial_data.get("category_key", "")
        return validate_listing_slug(value, str(category_key))

    def validate(self, attrs):
        attrs = super().validate(attrs)
        from .models import InstitutionCategoryConfig
        from .services import validate_category_profile_pattern, validate_listing_slug

        listing_slug = attrs.get(
            "listing_slug",
            getattr(self.instance, "listing_slug", "") if self.instance else "",
        )
        category_key = getattr(self.instance, "category_key", None) or attrs.get("category_key")
        slug = validate_listing_slug(listing_slug, str(category_key or ""))
        qs = InstitutionCategoryConfig.objects.exclude(pk=getattr(self.instance, "pk", None))
        if qs.filter(listing_slug=slug).exists():
            raise serializers.ValidationError({"listing_slug": "This URL segment is already used by another category."})
        attrs["listing_slug"] = slug
        profile_pattern = attrs.get(
            "profile_url_pattern",
            getattr(self.instance, "profile_url_pattern", ""),
        )
        if profile_pattern:
            try:
                attrs["profile_url_pattern"] = validate_category_profile_pattern(
                    profile_pattern,
                    category_key=str(category_key or ""),
                    listing_slug=slug,
                    exclude_id=getattr(self.instance, "pk", None),
                )
            except serializers.ValidationError as error:
                raise serializers.ValidationError(
                    {"profile_url_pattern": str(error.detail)}
                ) from error
        return attrs


class SocialProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = SocialProfile
        fields = "__all__"
        read_only_fields = ["profile_id"]

    def validate_url(self, value):
        if not value.startswith(("https://", "http://")):
            raise serializers.ValidationError("Enter a full http or https URL.")
        return value


class UrlTemplateSerializer(serializers.ModelSerializer):
    preview = serializers.SerializerMethodField()

    class Meta:
        model = UrlTemplate
        fields = "__all__"
        read_only_fields = ["template_id", "key", "updated_at", "preview"]

    def get_preview(self, obj):
        from .services import preview_pattern
        return preview_pattern(obj.pattern)

    def validate_pattern(self, value):
        key = getattr(self.instance, "key", self.initial_data.get("key"))
        if not getattr(self.instance, "applicable", True):
            raise serializers.ValidationError("This route is not served by the website yet.")
        return validate_url_pattern(
            key,
            value,
            exclude_id=getattr(self.instance, "pk", None),
        )


class EmailTemplateVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailTemplateVersion
        fields = ["version_id", "template", "subject", "html_content", "text_content", "created_by", "created_at"]
        read_only_fields = ["version_id", "template", "subject", "html_content", "text_content", "created_by", "created_at"]


class AnnouncementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = "__all__"
        read_only_fields = ["announcement_id", "created_at", "updated_at", "created_by", "updated_by"]


class ContentVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContentVersion
        fields = "__all__"
        read_only_fields = ["version_id", "created_at", "created_by"]


class AuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.get_full_name", read_only=True)

    class Meta:
        model = AuditLog
        fields = ["audit_id", "actor", "actor_name", "action", "content_type", "object_id", "changes", "ip_address", "created_at"]
        read_only_fields = fields


class InstitutionSEOOverrideSerializer(serializers.ModelSerializer):
    school_name = serializers.CharField(source="school.school_name", read_only=True)
    profile_slug = serializers.SlugField(max_length=300, required=False, allow_blank=True)
    url_template_pattern = serializers.SerializerMethodField()
    url_placeholders = serializers.SerializerMethodField()

    class Meta:
        model = InstitutionSEOOverride
        fields = [
            "override_id", "school", "school_name", "profile_slug",
            "url_template_pattern", "url_placeholders",
            "seo_title", "meta_description",
            "canonical_path", "robots", "open_graph", "twitter_card", "updated_at",
        ]
        read_only_fields = [
            "override_id",
            "updated_at",
            "school_name",
            "url_template_pattern",
            "url_placeholders",
        ]
        extra_kwargs = {"profile_slug": {"required": False}}

    def get_url_template_pattern(self, obj):
        from .services import active_school_detail_pattern

        return active_school_detail_pattern()

    def get_url_placeholders(self, obj):
        from .services import URL_PLACEHOLDER_CATALOG

        return [
            {"token": token, "description": description}
            for token, description in URL_PLACEHOLDER_CATALOG.get("school_detail", [])
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["profile_slug"] = instance.school.slug if instance.school_id else ""
        return data

    def validate_profile_slug(self, value):
        from apps.schools.utils import unique_school_slug

        cleaned = (value or "").strip()
        if not cleaned:
            return ""
        school_id = None
        if self.instance and self.instance.school_id:
            school_id = self.instance.school_id
        elif self.initial_data.get("school"):
            school_id = self.initial_data.get("school")
        return unique_school_slug(cleaned, school_id)

    def _apply_profile_slug(self, instance, slug_value):
        slug = (slug_value or "").strip()
        if not slug or not instance.school_id:
            return
        school = instance.school
        if school.slug == slug:
            return
        school.slug = slug
        school.save(update_fields=["slug"])

    def create(self, validated_data):
        profile_slug = validated_data.pop("profile_slug", "")
        instance = super().create(validated_data)
        self._apply_profile_slug(instance, profile_slug)
        return instance

    def update(self, instance, validated_data):
        profile_slug = validated_data.pop("profile_slug", None)
        instance = super().update(instance, validated_data)
        if profile_slug is not None:
            self._apply_profile_slug(instance, profile_slug)
        return instance
