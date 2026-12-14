from django import template

register = template.Library()

WEBSITE_ADMIN_SECTIONS = (
    (
        "Site setup",
        {
            "SiteSettings",
            "BrandingSettings",
            "FooterSettings",
            "SocialProfile",
            "NavigationMenu",
        },
    ),
    (
        "Pages & content",
        {
            "WebsitePage",
            "PageSection",
            "ManagedText",
            "HomepageBanner",
            "Announcement",
            "LegalDocument",
            "MediaAsset",
        },
    ),
    (
        "SEO & URLs",
        {
            "SEOSettings",
            "InstitutionCategoryConfig",
            "InstitutionSEOOverride",
            "UrlTemplate",
            "RedirectRule",
        },
    ),
    (
        "Operations & history",
        {
            "EmailTemplate",
            "ContentVersion",
            "AuditLog",
        },
    ),
)


@register.simple_tag
def website_admin_sections(app_list):
    models = [
        model
        for app in app_list
        for model in app.get("models", [])
    ]
    sections = []
    included = set()

    for label, object_names in WEBSITE_ADMIN_SECTIONS:
        section_models = [
            model for model in models if model.get("object_name") in object_names
        ]
        if section_models:
            sections.append({"label": label, "models": section_models})
            included.update(model.get("object_name") for model in section_models)

    remaining = [
        model for model in models if model.get("object_name") not in included
    ]
    if remaining:
        sections.append({"label": "Other website settings", "models": remaining})

    return sections
