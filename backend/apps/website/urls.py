from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AnnouncementViewSet, AuditLogViewSet, BrandingSettingsViewSet,
    ContentVersionViewSet, EmailTemplateViewSet, FooterSettingsViewSet,
    LegalDocumentViewSet, MediaAssetViewSet, NavigationItemViewSet,
    NavigationMenuViewSet, PageSectionViewSet, PublicWebsiteConfigurationView,
    RedirectRuleViewSet, SEOSettingsViewSet, SiteSettingsViewSet,
    WebsitePageViewSet,
)

app_name = "website"

router = DefaultRouter()
router.register("settings", SiteSettingsViewSet, basename="website-settings")
router.register("branding", BrandingSettingsViewSet, basename="website-branding")
router.register("pages", WebsitePageViewSet, basename="website-pages")
router.register("sections", PageSectionViewSet, basename="website-sections")
router.register("navigation", NavigationMenuViewSet, basename="website-navigation")
router.register("navigation-items", NavigationItemViewSet, basename="website-navigation-items")
router.register("footer", FooterSettingsViewSet, basename="website-footer")
router.register("legal", LegalDocumentViewSet, basename="website-legal")
router.register("seo", SEOSettingsViewSet, basename="website-seo")
router.register("redirects", RedirectRuleViewSet, basename="website-redirects")
router.register("media", MediaAssetViewSet, basename="website-media")
router.register("email-templates", EmailTemplateViewSet, basename="website-email-templates")
router.register("announcements", AnnouncementViewSet, basename="website-announcements")
router.register("versions", ContentVersionViewSet, basename="website-versions")
router.register("audit", AuditLogViewSet, basename="website-audit")
router.register("public/config", PublicWebsiteConfigurationView, basename="website-public-config")

urlpatterns = [path("", include(router.urls))]
