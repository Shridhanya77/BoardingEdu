from django.db import migrations


def seed_configuration(apps, schema_editor):
    SiteSettings = apps.get_model("website", "SiteSettings")
    BrandingSettings = apps.get_model("website", "BrandingSettings")
    FooterSettings = apps.get_model("website", "FooterSettings")
    NavigationMenu = apps.get_model("website", "NavigationMenu")
    NavigationItem = apps.get_model("website", "NavigationItem")
    LegalDocument = apps.get_model("website", "LegalDocument")

    SiteSettings.objects.get_or_create(singleton_id=1)
    BrandingSettings.objects.get_or_create(
        singleton_id=1,
        defaults={
            "brand_name": "BoardingEdu",
            "tagline": "Find the right school for your child",
            "description": "Explore, compare, and enquire with schools across India.",
        },
    )
    FooterSettings.objects.update_or_create(
        singleton_id=1,
        defaults={
            "company_description": "Connecting Parents & Schools Across India",
            "copyright_text": "© 2026 BoardingEdu Technologies Pvt. Ltd. · All rights reserved.",
            "email": "boardingedu21@gmail.com",
            "phone": "+919999999999",
        },
    )

    header, _ = NavigationMenu.objects.get_or_create(
        key="header",
        defaults={"name": "Primary navigation", "enabled": True},
    )
    if not header.items.exists():
        for index, (label, url) in enumerate([
            ("Home", "/"),
            ("Explore Schools", "/india/"),
            ("Guides", "/guides/"),
            ("Compare Schools", "/compare/"),
        ]):
            NavigationItem.objects.create(menu=header, label=label, url=url, sort_order=index, enabled=True)

    footer, _ = NavigationMenu.objects.get_or_create(
        key="footer",
        defaults={"name": "Footer navigation", "enabled": True},
    )
    if not footer.items.exists():
        for index, (label, url) in enumerate([
            ("About Us", "/about/"),
            ("Contact Us", "/contact/"),
            ("Privacy Policy", "/privacy/"),
            ("Terms of Use", "/terms/"),
        ]):
            NavigationItem.objects.create(menu=footer, label=label, url=url, sort_order=index, enabled=True)

    LegalDocument.objects.update_or_create(
        slug="privacy",
        defaults={
            "document_type": "PRIVACY",
            "title": "Privacy Policy",
            "status": "PUBLISHED",
            "content": "BoardingEdu collects the information you submit so we can show school listings, send enquiries, and connect you with counselling.",
        },
    )
    LegalDocument.objects.update_or_create(
        slug="terms",
        defaults={
            "document_type": "TERMS",
            "title": "Terms of Use",
            "status": "PUBLISHED",
            "content": "By using BoardingEdu you agree to use the directory for personal school research.",
        },
    )


def remove_configuration(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_configuration, remove_configuration),
    ]
