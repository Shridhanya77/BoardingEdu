from django.db import migrations


TEXTS = [
    ("home.hero.kicker", "Homepage kicker", "Homepage", "MADE FOR YOUR SCHOOL SEARCH", 40, 12, 48),
    ("home.hero.heading", "Homepage heading", "Homepage", "Find the Right School", 40, 12, 55),
    ("home.hero.heading_highlight", "Homepage heading highlight", "Homepage", "for Your Child", 24, 8, 40),
    ("home.hero.description", "Homepage description", "Homepage", "Compare school fees, boards, and facilities. Find the right fit for your child.", 140, 40, 220),
    ("home.hero.search_placeholder", "Search placeholder", "Homepage", "Search a school, city, state, or board", 60, 20, 80),
    ("home.explore.heading", "Explore heading", "Homepage", "Find What You're Looking For", 55, 12, 70),
]

CATEGORIES = [
    ("BOARDING_SCHOOLS", ["FULL-BOARDING"], "Boarding Schools", "/schools/boarding-schools/", 1),
    ("DAY_SCHOOLS", ["DAY"], "Day Schools", "/schools/day-schools/", 2),
    ("DAY_BOARDING_SCHOOLS", ["DAY-BOARDING"], "Day Boarding Schools", "/schools/", 3),
    ("ENGINEERING_COLLEGES", [], "Engineering Colleges", "", 4),
    ("MANAGEMENT_COLLEGES", [], "Management Colleges", "", 5),
]

URLS = [
    ("homepage", "Homepage", "/", True, "Served by the site root."),
    ("school_directory", "School listings", "/schools/", True, "Directory of published schools."),
    ("boarding_listing", "Boarding school listings", "/schools/boarding-schools/", True, ""),
    ("day_listing", "Day school listings", "/schools/day-schools/", True, ""),
    ("state_page", "State pages", "/{country}/{state}/", True, ""),
    ("city_page", "City pages", "/{country}/{state}/{city}/", True, ""),
    ("school_detail", "School detail pages", "/{country}/{state}/{city}/{slug}/", True, "Existing school slugs are not rewritten."),
    ("blog_listing", "Blog listing", "/blogs/", True, ""),
    ("blog_detail", "Blog detail pages", "/blogs/{slug}/", True, ""),
    ("about", "About page", "/about/", True, ""),
    ("contact", "Contact page", "/contact/", True, ""),
    ("counselling", "Counselling page", "/counselling/", True, ""),
    ("engineering_listing", "Engineering college listings", "/colleges/engineering/", False, "No college routes exist yet. This template is not applied."),
    ("management_listing", "Management college listings", "/colleges/management/", False, "No college routes exist yet. This template is not applied."),
]

OTP_VARIABLES = ["user_name", "user_email", "otp_code", "site_name", "site_url", "support_email", "expiry_minutes"]


def seed(apps, schema_editor):
    ManagedText = apps.get_model("website", "ManagedText")
    InstitutionCategoryConfig = apps.get_model("website", "InstitutionCategoryConfig")
    UrlTemplate = apps.get_model("website", "UrlTemplate")
    EmailTemplate = apps.get_model("website", "EmailTemplate")

    for key, label, group, value, limit, floor, ceiling in TEXTS:
        ManagedText.objects.get_or_create(
            key=key,
            defaults={
                "label": label,
                "group": group,
                "value": value,
                "max_characters": limit,
                "floor": floor,
                "ceiling": ceiling,
                "status": "PUBLISHED",
            },
        )

    for key, codes, name, path, order in CATEGORIES:
        InstitutionCategoryConfig.objects.get_or_create(
            category_key=key,
            defaults={
                "school_type_codes": codes,
                "display_name": name,
                "title": name,
                "heading": name,
                "contact_phone": "9999999999",
                "whatsapp_number": "9999999999",
                "canonical_path": path,
                "is_active": bool(codes),
                "show_contact": True,
                "display_order": order,
                "cta_text": "Explore",
                "cta_url": path or "/",
            },
        )

    for key, name, pattern, applicable, notes in URLS:
        UrlTemplate.objects.get_or_create(
            key=key,
            defaults={"name": name, "pattern": pattern, "applicable": applicable, "notes": notes},
        )

    EmailTemplate.objects.get_or_create(
        key="email_verification_otp",
        defaults={
            "name": "Email verification OTP",
            "subject": "Verify your {site_name} email",
            "text_content": "Your {site_name} verification code is {otp_code}. It expires in {expiry_minutes} minutes.",
            "html_content": "<p>Your {site_name} verification code is <strong>{otp_code}</strong>.</p><p>It expires in {expiry_minutes} minutes.</p>",
            "variables": OTP_VARIABLES,
            "status": "PUBLISHED",
            "sender_name": "BoardingEdu",
        },
    )
    for key, name, subject in [
        ("login_otp", "Login OTP", "Your {site_name} sign-in code"),
        ("forgot_password_otp", "Forgot password OTP", "Your {site_name} password reset code"),
        ("email_change_verification", "Email change verification", "Confirm your new {site_name} email"),
    ]:
        EmailTemplate.objects.get_or_create(
            key=key,
            defaults={
                "name": name,
                "subject": subject,
                "text_content": "Your verification code is {otp_code}. It expires in {expiry_minutes} minutes.",
                "html_content": "<p>Your verification code is <strong>{otp_code}</strong>.</p><p>It expires in {expiry_minutes} minutes.</p>",
                "variables": OTP_VARIABLES,
                "status": "PUBLISHED",
                "sender_name": "BoardingEdu",
            },
        )


def unseed(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0004_cms_public_controls"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
