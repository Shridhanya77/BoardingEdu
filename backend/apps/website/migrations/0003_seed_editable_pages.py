from django.db import migrations
from django.utils import timezone


def seed_pages(apps, schema_editor):
    WebsitePage = apps.get_model("website", "WebsitePage")
    PageSection = apps.get_model("website", "PageSection")

    pages = {
        "home": {
            "title": "Homepage",
            "description": "Main public homepage",
            "sections": [
                ("HERO", "Homepage hero", "Main homepage heading and search introduction", {
                    "kicker": "MADE FOR YOUR SCHOOL SEARCH",
                    "heading": "Find the Right School",
                    "heading_highlight": "for Your Child",
                    "description": "Compare school fees, boards, and facilities. Find the right fit for your child.",
                    "search_placeholder": "Search a school, city, state, or board",
                    "search_aria": "Search schools and locations",
                    "button_label": "Search",
                }),
            ],
        },
        "about": {
            "title": "About Us",
            "description": "Information about BoardingEdu",
            "sections": [
                ("HERO", "About BoardingEdu", "Make your school search clearer.", {
                    "eyebrow": "ABOUT BOARDINGEDU",
                    "description": "Finding a school is a big decision. BoardingEdu brings school discovery into one place.",
                    "button_label": "Explore schools",
                    "button_url": "/india/",
                }),
                ("TEXT", "Our purpose", "A helpful starting point for every family", {
                    "body": "We organize published school directory information into useful profiles and search pages.",
                }),
                ("CTA", "Need a hand?", "Our team can help you take the next step.", {
                    "description": "Get in touch with us for school search help and admission guidance.",
                    "button_label": "Contact BoardingEdu",
                    "button_url": "/contact/",
                }),
            ],
        },
        "contact": {
            "title": "Contact Us",
            "description": "Contact and callback information",
            "sections": [
                ("HERO", "Let’s make your school search easier.", "", {
                    "eyebrow": "CONTACT BOARDINGEDU",
                    "description": "Have a question about finding a school or using the directory? Reach out to our team.",
                }),
                ("CONTACT", "Contact options", "", {
                    "email_label": "EMAIL OUR TEAM",
                    "phone_label": "CALL US",
                    "callback_title": "We’ll call you back.",
                    "callback_description": "Share just your name and phone number. Our team will follow up.",
                }),
            ],
        },
        "counselling": {
            "title": "Free Admission Counselling",
            "description": "Counselling and admission enquiry page",
            "sections": [
                ("CTA", "Free admission counselling", "Share your contact details, preferred locations, and class.", {
                    "button_label": "Request a call",
                }),
            ],
        },
    }

    for slug, data in pages.items():
        page, _ = WebsitePage.objects.get_or_create(
            slug=slug,
            defaults={
                "title": data["title"],
                "description": data["description"],
                "status": "PUBLISHED",
                "is_homepage": slug == "home",
                "seo_title": data["title"],
                "seo_description": data["description"],
            },
        )
        if not page.sections.exists():
            for index, (section_type, title, subtitle, content) in enumerate(data["sections"]):
                PageSection.objects.create(
                    page=page,
                    section_type=section_type,
                    title=title,
                    subtitle=subtitle,
                    content=content,
                    sort_order=index,
                    enabled=True,
                    status="PUBLISHED",
                    published_at=timezone.now(),
                )


def remove_pages(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0002_seed_public_configuration"),
    ]
    operations = [
        migrations.RunPython(seed_pages, remove_pages),
    ]
