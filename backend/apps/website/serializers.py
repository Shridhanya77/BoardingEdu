from rest_framework import serializers

from .models import (
    Announcement, AuditLog, BrandingSettings, ContentVersion, EmailTemplate,
    FooterSettings, LegalDocument, MediaAsset, NavigationItem, NavigationMenu,
    PageSection, RedirectRule, SEOSettings, SiteSettings, WebsitePage,
)


class SingletonSerializerMixin:
    def update(self, instance, validated_data):
        instance.__class__.objects.filter(singleton_id=1).update(**validated_data)
        return instance.__class__.load()


class SiteSettingsSerializer(SingletonSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = SiteSettings
        fields = "__all__"
        read_only_fields = ["singleton_id", "updated_at"]


class BrandingSettingsSerializer(SingletonSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = BrandingSettings
        fields = "__all__"
        read_only_fields = ["singleton_id", "updated_at"]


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

    def create(self, validated_data):
        file = validated_data["file"]
        validated_data["mime_type"] = getattr(file, "content_type", "") or ""
        validated_data["size_bytes"] = getattr(file, "size", 0) or 0
        return super().create(validated_data)


class PageSectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PageSection
        fields = "__all__"
        read_only_fields = ["section_id", "created_at", "updated_at", "created_by", "updated_by"]


class WebsitePageSerializer(serializers.ModelSerializer):
    sections = PageSectionSerializer(many=True, required=False)

    class Meta:
        model = WebsitePage
        fields = "__all__"
        read_only_fields = ["page_id", "created_at", "updated_at", "created_by", "updated_by"]

    def validate_slug(self, value):
        return value.strip().lower()


class NavigationItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = NavigationItem
        fields = "__all__"
        read_only_fields = ["item_id"]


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


class SEOSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = SEOSettings
        fields = "__all__"
        read_only_fields = ["seo_id", "updated_at"]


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
