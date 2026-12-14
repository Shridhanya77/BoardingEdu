"""Validation, safe email rendering, and URL dry-runs."""

from __future__ import annotations

import re
from html import escape
from html.parser import HTMLParser

from django.core.exceptions import ValidationError
from django.utils.html import format_html, format_html_join
from rest_framework.exceptions import ValidationError as DRFValidationError

HEX_COLOR = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
TEMPLATE_TOKEN = re.compile(r"\{([a-z][a-z0-9_]*)\}")
APPROVED_FONTS = {"Inter", "Georgia", "Source Serif 4"}
PHONE_DIGITS = re.compile(r"\D+")

# Route keys that have a concrete page handler in the frontend. The patterns
# below are the defaults; each handler accepts a configurable path shape using
# its documented placeholders.
SUPPORTED_URL_PATTERNS = {
    "homepage": {"/"},
    "school_directory": {"/schools/"},
    "boarding_listing": {"/schools/boarding-schools/"},
    "day_listing": {"/schools/day-schools/"},
    "state_page": {"/{country}/{state}/"},
    "city_page": {"/{country}/{state}/{city}/"},
    "school_detail": {
        "/{country}/{state}/{city}/{slug}/",
        "/{slug}/{city}/{state}/{country}/",
    },
    "blog_listing": {"/blogs/"},
    "blog_detail": {"/blogs/{slug}/"},
    "about": {"/about/"},
    "contact": {"/contact/"},
    "counselling": {"/counselling/"},
    "compare": {"/compare/"},
    "reviews": {"/reviews/"},
    "fee_calculator": {"/fee-calculator/"},
    "engineering_listing": {"/colleges/engineering/", "/colleges/{category}/"},
    "management_listing": {"/colleges/management/", "/colleges/{category}/"},
    "guides": {"/guides/"},
    "grievance": {"/grievance/"},
    "cookies": {"/cookies/"},
}

URL_PATTERN_TOKENS = {
    "homepage": set(),
    "school_directory": {"listing_slug"},
    "boarding_listing": {"listing_slug"},
    "day_listing": {"listing_slug"},
    "state_page": {"country", "state", "listing_slug"},
    "city_page": {"country", "state", "city", "locality", "listing_slug"},
    "school_detail": {"country", "state", "city", "locality", "slug", "category"},
    "blog_listing": set(),
    "blog_detail": {"slug"},
    "about": set(),
    "contact": set(),
    "counselling": set(),
    "compare": set(),
    "reviews": set(),
    "fee_calculator": set(),
    "engineering_listing": {"category"},
    "management_listing": {"category"},
    "guides": set(),
    "grievance": set(),
    "cookies": set(),
}

URL_PATTERN_REQUIRED_TOKENS = {
    "state_page": {"country", "state"},
    "city_page": {"country", "state", "city"},
    "school_detail": {"country", "state", "city", "slug"},
    "blog_detail": {"slug"},
}

CMS_PAGE_URL_TOKENS = {"slug"}

SAMPLE_URL_VALUES = {
    "country": "india",
    "state": "uttarakhand",
    "city": "dehradun",
    "locality": "rajpur-road",
    "slug": "example-school",
    "category": "boarding-schools",
    "listing_slug": "boarding-schools",
}

# Documented placeholders for Django admin (must match what the Next.js app substitutes).
URL_PLACEHOLDER_CATALOG: dict[str, list[tuple[str, str]]] = {
    "school_detail": [
        ("{country}", "Country segment (geography slug, e.g. india)"),
        ("{state}", "State segment"),
        ("{city}", "City segment"),
        ("{slug}", "School profile slug — change below to rename the public URL"),
    ],
    "school_directory": [
        ("{listing_slug}", "Institution category listing slug (from category URLs settings)"),
    ],
    "boarding_listing": [
        ("{listing_slug}", "Boarding category listing slug"),
    ],
    "day_listing": [
        ("{listing_slug}", "Day-school category listing slug"),
    ],
    "state_page": [
        ("{country}", "Country segment"),
        ("{state}", "State segment"),
        ("{listing_slug}", "Optional typed listing suffix from category settings"),
    ],
    "city_page": [
        ("{country}", "Country segment"),
        ("{state}", "State segment"),
        ("{city}", "City segment"),
        ("{listing_slug}", "Optional typed listing suffix from category settings"),
    ],
    "place_listing": [
        ("{country}", "Country segment"),
        ("{state}", "State segment"),
        ("{city}", "City segment"),
        ("{locality}", "Locality / location segment when present"),
        ("{listing_slug}", "Institution category listing slug"),
    ],
    "boarding_listing": [("{listing_slug}", "Boarding schools category listing slug")],
    "day_listing": [("{listing_slug}", "Day schools category listing slug")],
    "blog_detail": [("{slug}", "Blog post slug")],
    "cms_page": [("{slug}", "CMS page slug")],
    "engineering_listing": [("{category}", "College category segment")],
    "management_listing": [("{category}", "College category segment")],
}

# Frontend path hints for Django admin “Open preview”.
MANAGED_TEXT_PREVIEW_PATHS = {
    "home.": "/",
    "listing.": "/schools/",
    "profile.": "/schools/",
    "counselling.": "/counselling/",
    "compare.": "/compare/",
    "college.": "/colleges/engineering/",
    "reviews.": "/reviews/",
    "auth.": "/login/",
    "fee.": "/fee-calculator/",
    "nav.": "/",
}


def preview_path_for_managed_text_key(key: str) -> str:
    for prefix, path in MANAGED_TEXT_PREVIEW_PATHS.items():
        if key.startswith(prefix):
            return path
    return "/"


DEFAULT_CATEGORY_LISTING_SLUGS = {
    "BOARDING_SCHOOLS": "boarding-schools",
    "DAY_SCHOOLS": "day-schools",
    "DAY_BOARDING_SCHOOLS": "day-boarding-schools",
}

RESERVED_LISTING_SLUGS = frozenset({
    "enquiry", "sitemap.xml", "board", "search", "home",
})

INSTITUTION_CATEGORY_PREVIEW_PATHS = {
    "BOARDING_SCHOOLS": "/schools/boarding-schools/",
    "DAY_SCHOOLS": "/schools/day-schools/",
    "DAY_BOARDING_SCHOOLS": "/schools/",
    "ENGINEERING_COLLEGES": "/colleges/engineering/",
    "MANAGEMENT_COLLEGES": "/colleges/management/",
}

INSTITUTION_CATEGORY_TEXT_LIMITS = {
    "contact_call_label": 40,
    "cta_text": 25,
    "display_name": 40,
    "heading": 70,
    "subtitle": 90,
}


def public_frontend_base_url() -> str:
    """Deployed site URL for admin live preview (never guess localhost if production is configured)."""
    from django.conf import settings as django_settings

    from .models import SiteSettings

    site = SiteSettings.load()
    for candidate in (
        site.frontend_base_url,
        site.website_url,
        site.canonical_url,
    ):
        raw = (candidate or "").strip()
        if raw.startswith("http://") or raw.startswith("https://"):
            return raw.rstrip("/")
    env_url = (getattr(django_settings, "PUBLIC_FRONTEND_URL", "") or "").strip()
    if env_url.startswith("http"):
        return env_url.rstrip("/")
    return ""


def build_live_preview_url(
    path: str,
    *,
    cms_focus: str = "",
    cms_section: str = "",
    cms_category: str = "",
    cms_category_field: str = "",
) -> str:
    from urllib.parse import quote, urlencode

    base = public_frontend_base_url()
    if not base:
        return ""
    normalized = path if path.startswith("/") else f"/{path}"
    params = {}
    if cms_focus:
        params["cms_focus"] = cms_focus
    if cms_section:
        params["cms_section"] = cms_section
    if cms_category:
        params["cms_category"] = cms_category
    if cms_category_field:
        params["cms_category_field"] = cms_category_field
    query = urlencode(params, quote_via=quote) if params else ""
    return f"{base}{normalized}{('?' + query) if query else ''}"


def preview_path_for_institution_category(category_key: str) -> str:
    return INSTITUTION_CATEGORY_PREVIEW_PATHS.get(category_key, "/schools/")


def default_listing_slug_for_category(category_key: str) -> str:
    return DEFAULT_CATEGORY_LISTING_SLUGS.get(category_key, "schools")


def validate_listing_slug(value: str, category_key: str = "") -> str:
    import re

    cleaned = (value or "").strip().lower().replace("_", "-")
    if not cleaned and category_key:
        cleaned = default_listing_slug_for_category(category_key)
    if not cleaned:
        raise DRFValidationError("Enter a URL segment for this category.")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", cleaned):
        raise DRFValidationError("Use lowercase letters, numbers, and hyphens only.")
    if cleaned in RESERVED_LISTING_SLUGS:
        raise DRFValidationError(f"{cleaned!r} is reserved and cannot be used as a listing slug.")
    if len(cleaned) > 48:
        raise DRFValidationError("Character limit reached. Maximum allowed: 48 characters.")
    return cleaned


def validate_institution_category_text(field: str, value: str) -> str:
    cleaned = (value or "").strip()
    limit = INSTITUTION_CATEGORY_TEXT_LIMITS.get(field)
    if limit and len(cleaned) > limit:
        raise DRFValidationError(
            f"Character limit reached. Maximum allowed: {limit} characters."
        )
    return cleaned

OTP_TEMPLATE_KEYS = {
    "register": "email_verification_otp",
    "login": "login_otp",
    "password_reset": "forgot_password_otp",
    "email_change": "email_change_verification",
    "school_change_review": "school_change_verification",
}

ALLOWED_HTML_TAGS = {"p", "br", "strong", "em", "ul", "ol", "li", "a", "h2", "h3", "h4", "blockquote"}
ALLOWED_HTML_ATTRS = {"a": {"href"}}


def normalize_public_phone(value):
    raw = (value or "").strip()
    if not raw:
        return ""
    digits = PHONE_DIGITS.sub("", raw)
    if len(digits) == 10:
        return digits
    if len(digits) == 12 and digits.startswith("91"):
        return digits
    if 10 <= len(digits) <= 15:
        return digits
    raise DRFValidationError("Enter a 10-digit number or a number with its country code.")


def tel_href(value):
    digits = PHONE_DIGITS.sub("", value or "")
    if not digits:
        return ""
    if len(digits) == 10:
        return f"tel:+91{digits}"
    return f"tel:+{digits}"


def whatsapp_href(value):
    digits = PHONE_DIGITS.sub("", value or "")
    if not digits:
        return ""
    if len(digits) == 10:
        digits = f"91{digits}"
    return f"https://wa.me/{digits}"


def validate_hex_color(value):
    if value and not HEX_COLOR.fullmatch(value.strip()):
        raise DRFValidationError("Enter a hex colour such as #0f3d2e.")
    return value.strip() if value else value


def validate_font(value):
    if value and value not in APPROVED_FONTS:
        raise DRFValidationError(f"Choose one of: {', '.join(sorted(APPROVED_FONTS))}.")
    return value


def validate_managed_text(instance):
    from .text_registry import TEXT_REGISTRY, registry_limit

    spec = TEXT_REGISTRY.get(instance.key)
    limit = spec.limit if spec else registry_limit(instance.key, getattr(instance, "max_characters", 80) or 80)
    override = (instance.value or "").strip()
    if spec and spec.field_type == "COLOR" and override:
        validate_hex_color(override)
    if len(override) > limit:
        raise ValidationError({
            "value": (
                f"Character limit reached. Maximum allowed: {limit} characters."
            ),
        })


def section_effective_title(section) -> str:
    return (section.title or "").strip() or (section.default_title or "").strip()


def section_effective_subtitle(section) -> str:
    return (section.subtitle or "").strip() or (section.default_subtitle or "").strip()


def section_effective_background(section) -> str:
    return (section.background_color or "").strip() or (section.default_background_color or "").strip()


def section_effective_content(section) -> dict:
    base = dict(section.default_content or {})
    override = section.content or {}
    if not isinstance(override, dict):
        return base
    merged = {**base, **override}
    return merged


def validate_route_pattern(pattern, *, allowed_tokens, required_tokens=()):
    value = (pattern or "").strip()
    if not value.startswith("/") or not value.endswith("/") or "?" in value or "#" in value:
        raise DRFValidationError(
            "Use an absolute path that starts and ends with /, without a query string or fragment."
        )
    if value != "/" and ("//" in value or any(part in {".", ".."} for part in value.split("/")[1:-1])):
        raise DRFValidationError("The route cannot contain empty, . or .. path segments.")
    if "{" in value or "}" in value:
        tokens = TEMPLATE_TOKEN.findall(value)
        if value.count("{") != len(tokens) or value.count("}") != len(tokens):
            raise DRFValidationError("Placeholders must use the form {token_name}.")
    else:
        tokens = []
    if len(tokens) != len(set(tokens)):
        raise DRFValidationError("Each placeholder can appear only once in a route.")
    unknown = set(tokens) - set(allowed_tokens)
    if unknown:
        raise DRFValidationError(
            "Unsupported placeholder(s): " + ", ".join(sorted(unknown)) + "."
        )
    missing = set(required_tokens) - set(tokens)
    if missing:
        raise DRFValidationError(
            "This route must include " + ", ".join(f"{{{name}}}" for name in sorted(missing)) + "."
        )
    for segment in value.strip("/").split("/") if value != "/" else []:
        if "{" in segment and not TEMPLATE_TOKEN.fullmatch(segment):
            raise DRFValidationError("Each placeholder must occupy a complete URL segment.")
    return value


def route_patterns_overlap(first, second):
    first_parts = (first or "").strip("/").split("/") if first != "/" else []
    second_parts = (second or "").strip("/").split("/") if second != "/" else []
    if len(first_parts) != len(second_parts):
        return False
    for left, right in zip(first_parts, second_parts):
        if left.startswith("{") and left.endswith("}"):
            continue
        if right.startswith("{") and right.endswith("}"):
            continue
        if left != right:
            return False
    return True


def render_url_pattern(pattern, values):
    rendered = pattern
    for token, value in values.items():
        rendered = rendered.replace("{" + token + "}", str(value))
    return rendered


def _validate_unique_route(pattern, queryset):
    for existing in queryset:
        if existing and route_patterns_overlap(pattern, existing):
            raise DRFValidationError(
                f"This route conflicts with an existing route pattern: {existing}"
            )


def validate_url_pattern(key, pattern, *, exclude_id=None):
    allowed_tokens = URL_PATTERN_TOKENS.get(key)
    if allowed_tokens is None:
        raise DRFValidationError(
            "This URL template has no active frontend route handler."
        )
    value = validate_route_pattern(
        pattern,
        allowed_tokens=allowed_tokens,
        required_tokens=URL_PATTERN_REQUIRED_TOKENS.get(key, ()),
    )
    from .models import InstitutionCategoryConfig, UrlTemplate, WebsitePage

    templates = UrlTemplate.objects.filter(applicable=True)
    if exclude_id is not None:
        templates = templates.exclude(pk=exclude_id)
    _validate_unique_route(value, templates.values_list("pattern", flat=True))
    _validate_unique_route(
        value,
        WebsitePage.objects.exclude(url_pattern="").values_list("url_pattern", flat=True),
    )
    if key == "school_detail":
        for category in InstitutionCategoryConfig.objects.exclude(profile_url_pattern=""):
            concrete = render_url_pattern(
                category.profile_url_pattern,
                {"category": category.listing_slug},
            )
            if route_patterns_overlap(value, concrete):
                raise DRFValidationError(
                    f"This route conflicts with the profile route for {category.display_name}."
                )
    return value


def validate_cms_page_pattern(pattern, *, exclude_id=None):
    value = validate_route_pattern(
        pattern,
        allowed_tokens=CMS_PAGE_URL_TOKENS,
        required_tokens={"slug"},
    )
    from .models import InstitutionCategoryConfig, UrlTemplate, WebsitePage

    templates = UrlTemplate.objects.filter(applicable=True).values_list("pattern", flat=True)
    pages = WebsitePage.objects.exclude(url_pattern="").exclude(pk=exclude_id)
    _validate_unique_route(value, templates)
    _validate_unique_route(value, pages.values_list("url_pattern", flat=True))
    for category in InstitutionCategoryConfig.objects.exclude(profile_url_pattern=""):
        concrete = render_url_pattern(
            category.profile_url_pattern,
            {"category": category.listing_slug},
        )
        if route_patterns_overlap(value, concrete):
            raise DRFValidationError(
                f"This route conflicts with the profile route for {category.display_name}."
            )
    return value


def validate_category_profile_pattern(
    pattern,
    *,
    category_key,
    listing_slug,
    exclude_id=None,
):
    value = validate_route_pattern(
        pattern,
        allowed_tokens={"country", "state", "city", "locality", "slug", "category"},
        required_tokens={"country", "state", "city", "slug"},
    )
    from .models import InstitutionCategoryConfig, UrlTemplate, WebsitePage

    concrete = render_url_pattern(value, {"category": listing_slug})
    for existing in (
        UrlTemplate.objects.filter(key="school_detail", applicable=True)
        .values_list("pattern", flat=True)
    ):
        if route_patterns_overlap(concrete, existing):
            raise DRFValidationError(
                f"This profile route conflicts with the active school URL template: {existing}"
            )
    categories = InstitutionCategoryConfig.objects.exclude(pk=exclude_id).exclude(
        profile_url_pattern="",
    )
    for category in categories:
        existing = render_url_pattern(
            category.profile_url_pattern,
            {"category": category.listing_slug},
        )
        if route_patterns_overlap(concrete, existing):
            raise DRFValidationError(
                f"This profile route conflicts with category {category.display_name}."
            )
    _validate_unique_route(
        concrete,
        WebsitePage.objects.exclude(url_pattern="").values_list("url_pattern", flat=True),
    )
    return value


def preview_pattern(pattern):
    rendered = pattern
    for token, sample in SAMPLE_URL_VALUES.items():
        rendered = rendered.replace("{" + token + "}", sample)
    return rendered


def active_school_detail_pattern(category_key: str | None = None) -> str:
    from .models import InstitutionCategoryConfig, UrlTemplate

    if category_key:
        category = InstitutionCategoryConfig.objects.filter(
            category_key=category_key,
        ).first()
        if category and category.profile_url_pattern:
            return category.profile_url_pattern

    row = UrlTemplate.objects.filter(key="school_detail", applicable=True).first()
    if row and row.pattern:
        return row.pattern
    return "/{slug}/{city}/{state}/{country}/"


def school_profile_path_for_school(
    school,
    *,
    slug: str | None = None,
    pattern: str | None = None,
    category_key: str | None = None,
) -> str:
    from apps.schools.slug_utils import seo_slug
    from .models import InstitutionCategoryConfig

    category_key = (
        category_key
        if category_key is not None
        else getattr(school, "primary_url_category", "")
    )
    if not category_key:
        type_codes = {
            (school_type.type_code or "").strip().upper().replace("_", "-")
            for school_type in school.school_types.all()
        }
        category_key = (
            "DAY_BOARDING_SCHOOLS"
            if "DAY-BOARDING" in type_codes
            else "BOARDING_SCHOOLS"
            if type_codes.intersection({"FULL-BOARDING", "BOARDING"})
            else "DAY_SCHOOLS"
            if "DAY" in type_codes
            else ""
        )
    category = InstitutionCategoryConfig.objects.filter(category_key=category_key).first() if category_key else None
    pattern = pattern or (
        category.profile_url_pattern if category and category.profile_url_pattern
        else active_school_detail_pattern()
    )
    path = pattern
    values = {
        "country": seo_slug(getattr(school.country, "slug", None) or school.country.country_name),
        "state": seo_slug(getattr(school.state, "slug", None) or school.state.state_name),
        "city": seo_slug(getattr(school.city, "slug", None) or school.city.city_name),
        "slug": seo_slug(slug or school.slug),
        "locality": seo_slug(
            getattr(getattr(school, "location", None), "slug", None)
            or getattr(getattr(school, "location", None), "location_name", "")
        ),
        "category": seo_slug(category.listing_slug) if category else "",
    }
    if not values["locality"] and "/{locality}/" in path:
        path = path.replace("/{locality}/", "/")
    for token, value in values.items():
        path = path.replace("{" + token + "}", value)
    if not path.startswith("/"):
        path = f"/{path}"
    if not path.endswith("/"):
        path = f"{path}/"
    return path


def ensure_school_profile_redirect(
    school,
    previous_slug: str,
    previous_category_key: str,
) -> None:
    from apps.schools.slug_utils import seo_slug
    from .models import RedirectRule

    old_path = school_profile_path_for_school(
        school,
        slug=previous_slug,
        category_key=previous_category_key,
    )
    new_path = school_profile_path_for_school(school)
    if old_path == new_path:
        return
    RedirectRule.objects.update_or_create(
        source_path=old_path,
        defaults={
            "destination_path": new_path,
            "status_code": 301,
            "enabled": True,
        },
    )
    old_key = seo_slug(previous_slug)
    new_key = seo_slug(school.slug)
    if old_key and old_key != new_key:
        RedirectRule.objects.update_or_create(
            source_path=f"/schools/{old_key}/",
            defaults={
                "destination_path": new_path,
                "status_code": 301,
                "enabled": True,
            },
        )


def url_placeholder_help_html(template_key: str) -> str:
    rows = URL_PLACEHOLDER_CATALOG.get(template_key) or []
    if not rows:
        return "No placeholder reference for this template."
    return format_html(
        '<ul style="margin:0;padding-left:1.25rem;">{}</ul>',
        format_html_join(
            "",
            "<li><code>{}</code> — {}</li>",
            rows,
        ),
    )


def url_dry_run(template, proposed_pattern):
    from apps.schools.models import School

    validate_url_pattern(
        template.key,
        proposed_pattern,
        exclude_id=template.pk,
    )
    changed = proposed_pattern != template.pattern
    return {
        "key": template.key,
        "old_pattern": template.pattern,
        "proposed_pattern": proposed_pattern,
        "old_preview": preview_pattern(template.pattern),
        "proposed_preview": preview_pattern(proposed_pattern),
        "existing_school_records": School.objects.count(),
        "slugs_that_would_change": 0,
        "redirects_that_would_be_created": int(changed),
        "existing_slugs_unchanged": True,
        "confirmation_required": changed,
        "detail": (
            "Changing this template updates generated URLs without rewriting record slugs. "
            "A permanent redirect from the previous route pattern will be created."
        ),
    }


def template_tokens(value):
    return set(TEMPLATE_TOKEN.findall(value or ""))


def validate_email_template(template):
    if re.search(r"(\{\{|\{%|\$\{|<script)", template.html_content or "", re.I):
        raise DRFValidationError("Templates cannot contain code. Use {variable_name} placeholders only.")
    if re.search(r"(\{\{|\{%|\$\{)", template.text_content or ""):
        raise DRFValidationError("Templates cannot contain code. Use {variable_name} placeholders only.")
    allowed = set(template.variables or [])
    used = template_tokens(template.subject) | template_tokens(template.html_content) | template_tokens(template.text_content)
    unknown = sorted(used - allowed)
    if unknown:
        raise DRFValidationError(f"Unknown template variables: {', '.join(unknown)}.")
    if template.key in OTP_TEMPLATE_KEYS.values():
        if "otp_code" not in used or "expiry_minutes" not in used:
            raise DRFValidationError("OTP emails must include {otp_code} and {expiry_minutes}.")


def render_email_template(template, context):
    allowed = set(template.variables or [])

    def replace(match):
        key = match.group(1)
        if key not in allowed:
            return ""
        return escape(str(context.get(key, "")), quote=True)

    subject = TEMPLATE_TOKEN.sub(replace, template.subject or "")
    html = TEMPLATE_TOKEN.sub(replace, template.html_content or "")
    text = TEMPLATE_TOKEN.sub(lambda match: str(context.get(match.group(1), "")) if match.group(1) in allowed else "", template.text_content or "")
    return subject, text, html


class _HtmlSanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag not in ALLOWED_HTML_TAGS:
            return
        allowed = ALLOWED_HTML_ATTRS.get(tag, set())
        cleaned = []
        for name, value in attrs:
            if name not in allowed or value is None:
                continue
            if name == "href" and not re.match(r"^(https?:|/)", value, re.I):
                continue
            cleaned.append(f'{name}="{escape(value, quote=True)}"')
        attr_text = (" " + " ".join(cleaned)) if cleaned else ""
        self.parts.append(f"<{tag}{attr_text}>")

    def handle_endtag(self, tag):
        if tag in ALLOWED_HTML_TAGS and tag != "br":
            self.parts.append(f"</{tag}>")

    def handle_data(self, data):
        self.parts.append(escape(data))

    def handle_startendtag(self, tag, attrs):
        if tag == "br":
            self.parts.append("<br>")


def sanitize_html(value):
    parser = _HtmlSanitizer()
    parser.feed(value or "")
    parser.close()
    return "".join(parser.parts)
