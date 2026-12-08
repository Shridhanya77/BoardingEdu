from django.db import transaction
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.users.permissions import IsSuperAdmin
from apps.users.models import User
from .models import (
    Announcement, AuditLog, BrandingSettings, ContentVersion, EmailTemplate,
    FooterSettings, LegalDocument, MediaAsset, NavigationItem, NavigationMenu,
    PageSection, PublishableModel, RedirectRule, SEOSettings, SiteSettings,
    WebsitePage,
)
from .serializers import (
    AnnouncementSerializer, AuditLogSerializer, BrandingSettingsSerializer,
    ContentVersionSerializer, EmailTemplateSerializer, FooterSettingsSerializer,
    LegalDocumentSerializer, MediaAssetSerializer, NavigationItemSerializer,
    NavigationMenuSerializer, PageSectionSerializer, RedirectRuleSerializer,
    SEOSettingsSerializer, SiteSettingsSerializer, WebsitePageSerializer,
)


class CMSViewSetMixin:
    audit_content_type = "website"

    def get_permissions(self):
        if self.request.method in {"GET", "HEAD", "OPTIONS"}:
            return [AllowAny()]
        return [IsSuperAdmin()]

    def _ip_address(self):
        request = getattr(self, "request", None)
        if request is None:
            return None
        return request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR")

    def _audit(self, action_name, instance=None, changes=None):
        request = getattr(self, "request", None)
        if not request or not getattr(request, "user", None) or not request.user.is_authenticated:
            return
        AuditLog.objects.create(
            actor=request.user,
            action=action_name,
            content_type=f"{instance._meta.app_label}.{instance._meta.model_name}" if instance else self.audit_content_type,
            object_id=str(getattr(instance, "pk", "")) if instance else "",
            changes=changes or {},
            ip_address=self._ip_address(),
        )

    def perform_create(self, serializer):
        kwargs = {}
        if hasattr(serializer.Meta.model, "created_by"):
            kwargs["created_by"] = self.request.user
            kwargs["updated_by"] = self.request.user
        instance = serializer.save(**kwargs)
        self._audit("create", instance)

    def perform_update(self, serializer):
        kwargs = {}
        if hasattr(serializer.Meta.model, "updated_by"):
            kwargs["updated_by"] = self.request.user
        instance = serializer.save(**kwargs)
        self._audit("update", instance)

    def perform_destroy(self, instance):
        object_id = str(instance.pk)
        content_type = f"{instance._meta.app_label}.{instance._meta.model_name}"
        instance.delete()
        AuditLog.objects.create(
            actor=self.request.user,
            action="delete",
            content_type=content_type,
            object_id=object_id,
            ip_address=self._ip_address(),
        )

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        instance = self.get_object()
        if not hasattr(instance, "status"):
            return Response({"detail": "This item cannot be published."}, status=400)
        instance.status = PublishableModel.STATUS_PUBLISHED
        instance.publish_at = None
        instance.published_at = timezone.now()
        instance.updated_by = request.user
        instance.save(update_fields=["status", "publish_at", "published_at", "updated_by", "updated_at"])
        self._audit("publish", instance)
        return Response(self.get_serializer(instance).data)

    @action(detail=True, methods=["post"])
    def unpublish(self, request, pk=None):
        instance = self.get_object()
        if not hasattr(instance, "status"):
            return Response({"detail": "This item cannot be unpublished."}, status=400)
        instance.status = PublishableModel.STATUS_DRAFT
        instance.updated_by = request.user
        instance.save(update_fields=["status", "updated_by", "updated_at"])
        self._audit("unpublish", instance)
        return Response(self.get_serializer(instance).data)

    @action(detail=True, methods=["post"])
    def snapshot(self, request, pk=None):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        version = ContentVersion.objects.create(
            content_type=f"{instance._meta.app_label}.{instance._meta.model_name}",
            object_id=str(instance.pk),
            label=request.data.get("label", ""),
            snapshot=serializer.data,
            created_by=request.user,
        )
        self._audit("snapshot", instance)
        return Response(ContentVersionSerializer(version).data, status=status.HTTP_201_CREATED)


class SingletonViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    http_method_names = ["get", "put", "patch", "head", "options"]

    def list(self, request, *args, **kwargs):
        instance = self.get_queryset().model.load()
        return Response(self.get_serializer(instance).data)


class SiteSettingsViewSet(SingletonViewSet):
    queryset = SiteSettings.objects.all()
    serializer_class = SiteSettingsSerializer


class BrandingSettingsViewSet(SingletonViewSet):
    queryset = BrandingSettings.objects.all()
    serializer_class = BrandingSettingsSerializer


class FooterSettingsViewSet(SingletonViewSet):
    queryset = FooterSettings.objects.all()
    serializer_class = FooterSettingsSerializer


class MediaAssetViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    queryset = MediaAsset.objects.all()
    serializer_class = MediaAssetSerializer
    filterset_fields = ["folder", "category"]
    search_fields = ["title", "alt_text", "description", "folder"]

    def perform_create(self, serializer):
        instance = serializer.save(uploaded_by=self.request.user)
        self._audit("upload", instance)


class WebsitePageViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    queryset = WebsitePage.objects.prefetch_related("sections").all()
    serializer_class = WebsitePageSerializer
    lookup_field = "slug"
    lookup_url_kwarg = "slug"
    filterset_fields = ["status", "is_homepage", "page_type"]
    search_fields = ["title", "slug", "description"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.method == "GET" and not getattr(self.request.user, "is_authenticated", False):
            return queryset.filter(status=WebsitePage.STATUS_PUBLISHED)
        return queryset

    @action(detail=True, methods=["post"])
    def restore(self, request, slug=None):
        instance = self.get_object()
        version_id = request.data.get("version_id")
        version = ContentVersion.objects.filter(version_id=version_id, content_type="website.websitepage", object_id=str(instance.pk)).first()
        if not version:
            return Response({"detail": "Version not found."}, status=404)
        snapshot = version.snapshot
        for field in ["title", "slug", "page_type", "description", "seo_title", "seo_description", "seo_keywords", "canonical_url", "robots", "sitemap_include", "structured_data", "open_graph", "twitter_card"]:
            if field in snapshot:
                setattr(instance, field, snapshot[field])
        instance.save()
        self._audit("restore", instance)
        return Response(self.get_serializer(instance).data)


class PageSectionViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    queryset = PageSection.objects.select_related("page", "background_image").all()
    serializer_class = PageSectionSerializer
    lookup_field = "section_id"
    lookup_url_kwarg = "section_id"
    filterset_fields = ["page", "section_type", "enabled", "status"]


class NavigationMenuViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    queryset = NavigationMenu.objects.prefetch_related("items").all()
    serializer_class = NavigationMenuSerializer
    lookup_field = "key"
    lookup_url_kwarg = "key"


class NavigationItemViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    queryset = NavigationItem.objects.select_related("menu", "parent").all()
    serializer_class = NavigationItemSerializer
    lookup_field = "item_id"
    lookup_url_kwarg = "item_id"
    filterset_fields = ["menu", "parent", "enabled"]


class LegalDocumentViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    queryset = LegalDocument.objects.all()
    serializer_class = LegalDocumentSerializer
    lookup_field = "slug"
    lookup_url_kwarg = "slug"
    filterset_fields = ["document_type", "status"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.method == "GET" and not getattr(self.request.user, "is_authenticated", False):
            return queryset.filter(status=LegalDocument.STATUS_PUBLISHED)
        return queryset


class SEOSettingsViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    queryset = SEOSettings.objects.all()
    serializer_class = SEOSettingsSerializer
    lookup_field = "path"


class RedirectRuleViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    queryset = RedirectRule.objects.all()
    serializer_class = RedirectRuleSerializer
    lookup_field = "redirect_id"
    lookup_url_kwarg = "redirect_id"


class EmailTemplateViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    queryset = EmailTemplate.objects.all()
    serializer_class = EmailTemplateSerializer
    lookup_field = "key"
    lookup_url_kwarg = "key"


class AnnouncementViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    queryset = Announcement.objects.all()
    serializer_class = AnnouncementSerializer
    filterset_fields = ["status", "tone"]


class ContentVersionViewSet(CMSViewSetMixin, viewsets.ReadOnlyModelViewSet):
    queryset = ContentVersion.objects.all()
    serializer_class = ContentVersionSerializer
    filterset_fields = ["content_type", "object_id"]


class AuditLogViewSet(CMSViewSetMixin, viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.select_related("actor").all()
    serializer_class = AuditLogSerializer
    filterset_fields = ["action", "content_type", "object_id"]


class PublicWebsiteConfigurationView(viewsets.ViewSet):
    permission_classes = [AllowAny]

    def list(self, request):
        from django.db.models import Q
        now = timezone.now()
        settings_obj = SiteSettings.load()
        branding = BrandingSettings.load()
        footer = FooterSettings.load()
        header = NavigationMenu.objects.filter(key="header", enabled=True).prefetch_related("items").first()
        footer_menu = NavigationMenu.objects.filter(key="footer", enabled=True).prefetch_related("items").first()
        announcements = Announcement.objects.filter(status=Announcement.STATUS_PUBLISHED).filter(
            Q(starts_at__isnull=True) | Q(starts_at__lte=now),
            Q(ends_at__isnull=True) | Q(ends_at__gte=now),
        )
        return Response({
            "settings": SiteSettingsSerializer(settings_obj, context={"request": request}).data,
            "branding": BrandingSettingsSerializer(branding, context={"request": request}).data,
            "footer": FooterSettingsSerializer(footer, context={"request": request}).data,
            "header": NavigationMenuSerializer(header, context={"request": request}).data if header else None,
            "footer_menu": NavigationMenuSerializer(footer_menu, context={"request": request}).data if footer_menu else None,
            "announcements": AnnouncementSerializer(announcements, many=True, context={"request": request}).data,
        })
