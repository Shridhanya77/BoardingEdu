from django.db import migrations, models
from django.utils import timezone


TEXTS = [
    ("home.process.eyebrow", "How it works eyebrow", "Homepage", "A CLEARER SCHOOL SEARCH", 40, 8, 48),
    ("home.process.heading", "How it works heading", "Homepage", "How BoardingEdu works", 40, 8, 70),
    ("home.compare.eyebrow", "Compare eyebrow", "Homepage", "YOUR SHORTLIST, SIDE BY SIDE", 40, 8, 48),
    ("home.compare.heading", "Compare heading", "Homepage", "Compare schools", 40, 8, 70),
    ("home.compare.description", "Compare description", "Homepage", "Shortlist up to three schools, then compare what matters to your family.", 140, 20, 220),
    ("home.states.eyebrow", "States eyebrow", "Homepage", "EXPLORE BY STATE", 32, 8, 48),
    ("home.states.heading", "States heading", "Homepage", "Top states for school search", 48, 8, 80),
    ("home.cities.eyebrow", "Cities eyebrow", "Homepage", "SCHOOL LOCATIONS", 32, 8, 48),
    ("home.cities.heading", "Cities heading", "Homepage", "Top cities for school search", 48, 8, 80),
    ("home.boards.eyebrow", "Boards eyebrow", "Homepage", "EXPLORE CURRICULA", 32, 8, 48),
    ("home.boards.heading", "Boards heading", "Homepage", "Browse by board", 40, 8, 70),
    ("home.featured.eyebrow", "Featured schools eyebrow", "Homepage", "A FEW PLACES TO BEGIN", 40, 8, 48),
    ("home.featured.heading", "Featured schools heading", "Homepage", "Featured schools", 40, 8, 70),
    ("home.featured.button", "Featured schools button", "Homepage", "Browse the directory", 32, 8, 40),
    ("home.talk.eyebrow", "Talk to us eyebrow", "Homepage", "NEED A HAND?", 24, 8, 40),
    ("home.talk.heading", "Talk to us heading", "Homepage", "Talk to our team", 40, 8, 70),
    ("home.talk.description", "Talk to us description", "Homepage", "Questions about your school search? We're happy to help.", 120, 20, 180),
    ("home.schools_cta.eyebrow", "School CTA eyebrow", "Homepage", "FOR SCHOOLS", 24, 8, 40),
    ("home.schools_cta.heading", "School CTA heading", "Homepage", "Are You a School?", 40, 8, 70),
    ("home.schools_cta.description", "School CTA description", "Homepage", "Showcase your school, connect with parents, and manage admission enquiries through BoardingEdu.", 180, 20, 240),
    ("home.schools_cta.primary", "School CTA primary button", "Homepage", "List Your School", 32, 8, 40),
    ("home.schools_cta.secondary", "School CTA secondary button", "Homepage", "Talk to us", 24, 8, 40),
    ("home.faq.eyebrow", "FAQ eyebrow", "Homepage", "FAQ", 16, 2, 24),
    ("home.faq.heading", "FAQ heading", "Homepage", "Common questions", 40, 8, 70),
    ("home.reviews.eyebrow", "Reviews eyebrow", "Homepage", "PARENT VOICES", 24, 8, 40),
    ("home.reviews.heading", "Reviews heading", "Homepage", "Reviews from school communities", 48, 8, 80),
    ("home.trust.heading", "Trust heading", "Homepage", "Information you can explore with confidence", 70, 12, 90),
    ("home.trust.description", "Trust description", "Homepage", "Making school discovery clearer for parents. Explore school information and compare available details before making a decision.", 180, 20, 240),
    ("home.counsel.heading", "Counselling prompt heading", "Homepage", "Need help choosing the right school?", 60, 12, 80),
    ("home.counsel.description", "Counselling prompt description", "Homepage", "Talk to an admission counsellor and get a shortlist based on class, city, and school type.", 160, 20, 220),
    ("home.counsel.button", "Counselling prompt button", "Homepage", "Book expert counselling", 40, 8, 48),
    ("home.categories.eyebrow", "Categories eyebrow", "Homepage", "EXPLORE", 24, 4, 32),
    ("home.categories.heading", "Categories heading", "Homepage", "Explore schools by category", 48, 8, 70),
    ("home.tools.eyebrow", "Parent tools eyebrow", "Homepage", "PARENT TOOLS", 24, 8, 40),
    ("home.tools.heading", "Parent tools heading", "Homepage", "Two quick checks before you shortlist", 55, 12, 80),
]

PROCESS_STEPS = [
    {"title": "Discover", "text": "Open a city, board, or school type."},
    {"title": "Compare", "text": "Line up fees, boards, and ratings."},
    {"title": "Enquire", "text": "Contact the schools on your shortlist."},
    {"title": "Get guidance", "text": "Ask for free admission counselling."},
]

SECTIONS = [
    ("COUNSEL_PROMPT", "Counselling prompt", "Need help choosing the right school?", {}),
    ("CATEGORIES", "School categories", "Explore schools by category", {}),
    ("TRUST", "Trust strip", "Information you can explore with confidence", {}),
    ("PROCESS", "How BoardingEdu works", "A clearer school search", {"steps": PROCESS_STEPS}),
    ("COMPARE", "Compare schools", "Shortlist up to three schools", {}),
    ("STATES", "Top states", "Explore by state", {}),
    ("CITIES", "Top cities", "School locations", {}),
    ("BOARDS", "Browse by board", "Explore curricula", {}),
    ("FEATURED", "Featured schools", "A few places to begin", {}),
    ("TALK", "Talk to our team", "Need a hand?", {}),
    ("SCHOOL_CTA", "Are You a School?", "For schools", {}),
    ("PARENT_TOOLS", "Parent tools", "Two quick checks before you shortlist", {}),
    ("FAQ", "Common questions", "FAQ", {}),
    ("REVIEWS", "Parent reviews", "Parent voices", {}),
]


def seed(apps, schema_editor):
    ManagedText = apps.get_model("website", "ManagedText")
    WebsitePage = apps.get_model("website", "WebsitePage")
    PageSection = apps.get_model("website", "PageSection")
    SEOSettings = apps.get_model("website", "SEOSettings")
    now = timezone.now()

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
                "published_at": now,
            },
        )

    page = WebsitePage.objects.filter(slug="home").first()
    if page is not None:
        for index, (section_type, title, subtitle, content) in enumerate(SECTIONS, start=1):
            PageSection.objects.get_or_create(
                page=page,
                section_type=section_type,
                defaults={
                    "title": title,
                    "subtitle": subtitle,
                    "content": content,
                    "sort_order": index,
                    "enabled": True,
                    "status": "PUBLISHED",
                    "published_at": now,
                },
            )

    SEOSettings.objects.get_or_create(
        path="/",
        defaults={
            "title": "Find the Right School for Your Child | BoardingEdu",
            "description": "Explore day, day boarding, and boarding schools in India. Compare locations, boards, fees, and facilities, then contact schools directly.",
            "robots": "index,follow",
            "sitemap_include": True,
            "open_graph": {
                "title": "Find the Right School for Your Child | BoardingEdu",
                "description": "Explore day and boarding schools in India. Compare locations, education boards, fees, and facilities.",
            },
            "twitter_card": {
                "card": "summary_large_image",
                "title": "Find the Right School for Your Child | BoardingEdu",
                "description": "Search, compare, and enquire with schools across India.",
            },
        },
    )


def unseed(apps, schema_editor):
    ManagedText = apps.get_model("website", "ManagedText")
    PageSection = apps.get_model("website", "PageSection")
    SEOSettings = apps.get_model("website", "SEOSettings")
    ManagedText.objects.filter(key__in=[item[0] for item in TEXTS]).delete()
    PageSection.objects.filter(section_type__in=[item[0] for item in SECTIONS], page__slug="home").delete()
    SEOSettings.objects.filter(path="/").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0006_homepagebanner_placement"),
    ]

    operations = [
        migrations.AddField(
            model_name="brandingsettings",
            name="surface_color",
            field=models.CharField(default="#f7f9fc", max_length=20),
        ),
        migrations.AddField(
            model_name="brandingsettings",
            name="heading_color",
            field=models.CharField(default="#12243a", max_length=20),
        ),
        migrations.AddField(
            model_name="brandingsettings",
            name="nav_background",
            field=models.CharField(default="#ffffff", max_length=20),
        ),
        migrations.AddField(
            model_name="brandingsettings",
            name="nav_text",
            field=models.CharField(default="#344b63", max_length=20),
        ),
        migrations.AddField(
            model_name="brandingsettings",
            name="footer_background",
            field=models.CharField(default="#04101f", max_length=20),
        ),
        migrations.AddField(
            model_name="brandingsettings",
            name="footer_text",
            field=models.CharField(default="#d4e1f2", max_length=20),
        ),
        migrations.AddField(
            model_name="brandingsettings",
            name="button_background",
            field=models.CharField(blank=True, default="", max_length=20),
        ),
        migrations.AddField(
            model_name="brandingsettings",
            name="button_text",
            field=models.CharField(default="#ffffff", max_length=20),
        ),
        migrations.AddField(
            model_name="brandingsettings",
            name="link_color",
            field=models.CharField(default="#17456b", max_length=20),
        ),
        migrations.AddField(
            model_name="brandingsettings",
            name="border_color",
            field=models.CharField(default="#e8edf2", max_length=20),
        ),
        migrations.AddField(
            model_name="brandingsettings",
            name="heading_font",
            field=models.CharField(default="Inter", max_length=160),
        ),
        migrations.RunPython(seed, unseed),
    ]
