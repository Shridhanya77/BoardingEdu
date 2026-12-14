from django.db.models import Q
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.users.permissions import IsSuperAdmin
from .models import (
    Announcement, AuditLog, BrandingSettings, ContentVersion, EmailTemplate,
    EmailTemplateVersion, FooterSettings, HomepageBanner, InstitutionCategoryConfig,
    InstitutionSEOOverride, LegalDocument, ManagedText, MediaAsset, NavigationItem, NavigationMenu,
    PageSection, PublishableModel, RedirectRule, SEOSettings, SiteSettings,
    SocialProfile, UrlTemplate, WebsitePage,
)
from .serializers import (
    AnnouncementSerializer, AuditLogSerializer, BrandingSettingsSerializer,
    ContentVersionSerializer, EmailTemplateSerializer, EmailTemplateVersionSerializer,
    FooterSettingsSerializer, HomepageBannerSerializer, InstitutionCategoryConfigSerializer,
    LegalDocumentSerializer, ManagedTextSerializer, MediaAssetSerializer, PublicManagedTextSerializer,
    NavigationItemSerializer, NavigationMenuSerializer, PageSectionSerializer,
    RedirectRuleSerializer, SEOSettingsSerializer, SiteSettingsSerializer,
    InstitutionSEOOverrideSerializer, SocialProfileSerializer, UrlTemplateSerializer, WebsitePageSerializer,
)
from .services import (
    render_email_template, url_dry_run, validate_url_pattern,
)


class CMSViewSetMixin:
    audit_content_type = "website"
    public_read = False

    def get_permissions(self):
        if self.public_read and self.action in {"list", "retrieve"}:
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


@method_decorator(never_cache, name="dispatch")
class WebsitePageViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    public_read = True
    queryset = WebsitePage.objects.prefetch_related("sections").all()
    serializer_class = WebsitePageSerializer
    lookup_field = "slug"
    lookup_url_kwarg = "slug"
    filterset_fields = ["status", "is_homepage", "page_type"]
    search_fields = ["title", "slug", "description"]

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        is_super = bool(user and user.is_authenticated and (user.is_superuser or getattr(user, "role", None) == "SUPER_ADMIN"))
        if not is_super:
            return queryset.filter(status=WebsitePage.STATUS_PUBLISHED)
        return queryset

    @action(detail=True, methods=["post"])
    def restore_defaults(self, request, slug=None):
        page = self.get_object()
        sections = page.sections.all()
        for section in sections:
            section.title = ""
            section.subtitle = ""
            section.content = {}
            section.background_color = ""
            section.save(update_fields=["title", "subtitle", "content", "background_color", "updated_at"])
        prefix_map = {
            "home": "home.",
            "listing": "listing.",
            "city": "listing.",
            "state": "listing.",
            "school-detail": "profile.",
            "counselling": "counselling.",
            "compare": "compare.",
            "engineering": "college.engineering.",
            "management": "college.management.",
        }
        prefix = prefix_map.get(page.slug, f"{page.slug}.")
        texts = ManagedText.objects.filter(key__startswith=prefix)
        count = texts.update(value="")
        self._audit("restore_page_defaults", page, changes={"texts_cleared": count, "sections": sections.count()})
        return Response(self.get_serializer(page).data)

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
    http_method_names = ["get", "put", "patch", "head", "options", "post"]

    @action(detail=True, methods=["post"])
    def clear_override(self, request, section_id=None):
        section = self.get_object()
        section.title = ""
        section.subtitle = ""
        section.content = {}
        section.background_color = ""
        section.save(update_fields=["title", "subtitle", "content", "background_color", "updated_at"])
        self._audit("clear_section_override", section)
        return Response(self.get_serializer(section).data)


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


@method_decorator(never_cache, name="dispatch")
class LegalDocumentViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    public_read = True
    queryset = LegalDocument.objects.all()
    serializer_class = LegalDocumentSerializer
    lookup_field = "slug"
    lookup_url_kwarg = "slug"
    filterset_fields = ["document_type", "status"]

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        is_super = bool(user and user.is_authenticated and (user.is_superuser or getattr(user, "role", None) == "SUPER_ADMIN"))
        if not is_super:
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

    def perform_update(self, serializer):
        previous = self.get_object()
        EmailTemplateVersion.objects.create(
            template=previous,
            subject=previous.subject,
            html_content=previous.html_content,
            text_content=previous.text_content,
            created_by=self.request.user,
        )
        super().perform_update(serializer)

    @action(detail=True, methods=["post"])
    def preview(self, request, key=None):
        template = self.get_object()
        sample = {name: f"sample-{name}" for name in (template.variables or [])}
        sample.update(request.data.get("context") or {})
        subject, text, html = render_email_template(template, sample)
        return Response({"subject": subject, "text": text, "html": html})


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


class HomepageBannerViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    queryset = HomepageBanner.objects.all()
    serializer_class = HomepageBannerSerializer
    lookup_field = "banner_id"
    lookup_url_kwarg = "banner_id"
    filterset_fields = ["status", "enabled", "audience"]
    search_fields = ["name", "heading", "subheading"]

    @action(detail=False, methods=["post"])
    def reorder(self, request):
        ordered_ids = request.data.get("banner_ids") or []
        if not isinstance(ordered_ids, list):
            return Response({"detail": "banner_ids must be a list."}, status=400)
        for index, banner_id in enumerate(ordered_ids):
            HomepageBanner.objects.filter(banner_id=banner_id).update(display_order=index)
        return Response(self.get_serializer(self.get_queryset(), many=True).data)


class ManagedTextViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    queryset = ManagedText.objects.all()
    serializer_class = ManagedTextSerializer
    lookup_field = "key"
    lookup_url_kwarg = "key"
    lookup_value_regex = "[^/]+"
    http_method_names = ["get", "put", "patch", "head", "options", "post"]
    filterset_fields = ["group", "status"]
    search_fields = ["label", "key", "value"]

    @action(detail=True, methods=["post"])
    def clear_override(self, request, key=None):
        instance = self.get_object()
        instance.value = ""
        instance.updated_by = request.user
        instance.save(update_fields=["value", "updated_by", "updated_at"])
        self._audit("clear_text_override", instance)
        return Response(self.get_serializer(instance).data)

    @action(detail=False, methods=["post"])
    def restore_defaults(self, request):
        scope = (request.data.get("scope") or "group").lower()
        prefix = (request.data.get("prefix") or "").strip()
        group = (request.data.get("group") or "").strip()
        if scope not in {"field", "group", "page", "website"}:
            return Response({"detail": "scope must be field, group, page, or website."}, status=400)
        if scope == "field":
            keys = request.data.get("keys") or []
            if not isinstance(keys, list) or not keys:
                return Response({"detail": "Provide keys as a non-empty list."}, status=400)
            queryset = ManagedText.objects.filter(key__in=keys)
        elif scope == "page":
            if not prefix:
                return Response({"detail": "Provide prefix for page scope, e.g. listing."}, status=400)
            queryset = ManagedText.objects.filter(key__startswith=f"{prefix}.")
        elif scope == "group":
            if not group:
                return Response({"detail": "Provide group name."}, status=400)
            queryset = ManagedText.objects.filter(group=group)
        else:
            queryset = ManagedText.objects.all()
        restored = queryset.update(value="")
        self._audit("restore_text_defaults", changes={"scope": scope, "count": restored})
        return Response({"restored": restored})


class InstitutionCategoryConfigViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    queryset = InstitutionCategoryConfig.objects.all()
    serializer_class = InstitutionCategoryConfigSerializer
    lookup_field = "category_key"
    lookup_url_kwarg = "category_key"
    http_method_names = ["get", "put", "patch", "head", "options"]
    search_fields = ["display_name", "category_key", "contact_phone"]


class InstitutionSEOOverrideViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    queryset = InstitutionSEOOverride.objects.select_related("school").all()
    serializer_class = InstitutionSEOOverrideSerializer
    lookup_field = "override_id"
    lookup_url_kwarg = "override_id"
    search_fields = ["school__school_name", "school__slug", "seo_title"]
    filterset_fields = ["school"]


class SocialProfileViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    queryset = SocialProfile.objects.all()
    serializer_class = SocialProfileSerializer
    lookup_field = "profile_id"
    lookup_url_kwarg = "profile_id"
    filterset_fields = ["is_active", "platform"]
    search_fields = ["platform", "url"]


class UrlTemplateViewSet(CMSViewSetMixin, viewsets.ModelViewSet):
    queryset = UrlTemplate.objects.all()
    serializer_class = UrlTemplateSerializer
    lookup_field = "key"
    lookup_url_kwarg = "key"
    http_method_names = ["get", "put", "patch", "head", "options", "post"]

    def create(self, request, *args, **kwargs):
        return Response({"detail": "URL templates are predefined."}, status=405)

    @action(detail=True, methods=["post"], url_path="dry-run")
    def dry_run(self, request, key=None):
        template = self.get_object()
        proposed = request.data.get("pattern") or template.pattern
        return Response(url_dry_run(template, proposed))

    @action(detail=True, methods=["post"])
    def confirm(self, request, key=None):
        template = self.get_object()
        proposed = request.data.get("pattern") or ""
        if request.data.get("confirm") is not True:
            return Response({"detail": "Set confirm to true after reviewing the dry run."}, status=400)
        validate_url_pattern(template.key, proposed, exclude_id=template.pk)
        preview = url_dry_run(template, proposed)
        template.pattern = proposed
        template.save(update_fields=["pattern", "updated_at"])
        self._audit("confirm_url_template", template, changes=preview)
        return Response(self.get_serializer(template).data)


@method_decorator(never_cache, name="dispatch")
class PublicRedirectsView(viewsets.ViewSet):
    permission_classes = [AllowAny]

    def list(self, request):
        return Response(RedirectRuleSerializer(
            RedirectRule.objects.filter(enabled=True),
            many=True,
            context={"request": request},
        ).data)


@method_decorator(never_cache, name="dispatch")
class PublicWebsiteConfigurationView(viewsets.ViewSet):
    permission_classes = [AllowAny]

    def list(self, request):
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
        banners = HomepageBanner.objects.filter(status=HomepageBanner.STATUS_PUBLISHED, enabled=True).filter(
            Q(starts_at__isnull=True) | Q(starts_at__lte=now),
            Q(ends_at__isnull=True) | Q(ends_at__gte=now),
        )
        payload = {
            "settings": SiteSettingsSerializer(settings_obj, context={"request": request}).data,
            "branding": BrandingSettingsSerializer(branding, context={"request": request}).data,
            "footer": FooterSettingsSerializer(footer, context={"request": request}).data,
            "header": NavigationMenuSerializer(header, context={"request": request}).data if header else None,
            "footer_menu": NavigationMenuSerializer(footer_menu, context={"request": request}).data if footer_menu else None,
            "announcements": AnnouncementSerializer(announcements, many=True, context={"request": request}).data,
            "banners": HomepageBannerSerializer(banners, many=True, context={"request": request}).data,
            "texts": PublicManagedTextSerializer(
                ManagedText.objects.filter(status=ManagedText.STATUS_PUBLISHED),
                many=True,
                context={"request": request},
            ).data,
            "categories": InstitutionCategoryConfigSerializer(
                InstitutionCategoryConfig.objects.filter(is_active=True),
                many=True,
                context={"request": request},
            ).data,
            "cms_pages": list(
                WebsitePage.objects.filter(status=WebsitePage.STATUS_PUBLISHED)
                .exclude(url_pattern="")
                .values("slug", "url_pattern")
            ),
            "social_links": SocialProfileSerializer(
                SocialProfile.objects.filter(is_active=True),
                many=True,
                context={"request": request},
            ).data,
            "url_templates": UrlTemplateSerializer(
                UrlTemplate.objects.filter(applicable=True),
                many=True,
                context={"request": request},
            ).data,
            "seo": {
                "items": SEOSettingsSerializer(
                    SEOSettings.objects.select_related(
                        "listing_board",
                        "listing_academic_year",
                    ),
                    many=True,
                    context={"request": request},
                ).data,
            },
            "redirects": RedirectRuleSerializer(
                RedirectRule.objects.filter(enabled=True),
                many=True,
                context={"request": request},
            ).data,
        }
        return Response(payload)
