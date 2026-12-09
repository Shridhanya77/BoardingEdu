from django.db import migrations, models
import django.db.models.deletion
import uuid
from django.utils import timezone


def sync_registry(apps, schema_editor):
    from apps.website.text_registry import TEXT_REGISTRY

    ManagedText = apps.get_model("website", "ManagedText")
    now = timezone.now()
    for key, spec in TEXT_REGISTRY.items():
        ManagedText.objects.get_or_create(
            key=key,
            defaults={
                "label": spec.label,
                "group": spec.group,
                "field_type": spec.field_type,
                "default_value": spec.default,
                "value": "",
                "max_characters": spec.limit,
                "status": "PUBLISHED",
                "published_at": now,
            },
        )


SEO_PATHS = [
    ("/about/", "About BoardingEdu | BoardingEdu", "Learn how BoardingEdu helps families discover and compare schools across India."),
    ("/contact/", "Contact BoardingEdu | BoardingEdu", "Reach the BoardingEdu team for school search help and platform questions."),
    ("/counselling/", "Free admission counselling | BoardingEdu", "Request free school admission counselling from BoardingEdu."),
    ("/compare/", "Compare Schools | BoardingEdu", "Compare selected day and boarding schools side by side."),
    ("/reviews/", "School Reviews & Ratings | BoardingEdu", "Read published parent reviews and ratings for schools across India."),
    ("/fee-calculator/", "School Fee Calculator | BoardingEdu", "Compare current published school fees by grade and school type."),
    ("/guides/", "School guides | BoardingEdu", "Practical guides for families comparing schools and admission timelines."),
    ("/grievance/", "Grievance | BoardingEdu", "How to raise a complaint about listings, counselling, or account information."),
    ("/cookies/", "Cookie policy | BoardingEdu", "How BoardingEdu uses cookies and similar technologies."),
    ("/schools/", "Find schools in India | BoardingEdu", "Search and compare day, day boarding, and boarding schools."),
    ("/colleges/engineering/", "Engineering colleges | BoardingEdu", "Explore engineering colleges across India on BoardingEdu."),
    ("/colleges/management/", "Management colleges | BoardingEdu", "Explore management and business colleges on BoardingEdu."),
]


def seed_seo_and_colleges(apps, schema_editor):
    SEOSettings = apps.get_model("website", "SEOSettings")
    InstitutionCategoryConfig = apps.get_model("website", "InstitutionCategoryConfig")
    UrlTemplate = apps.get_model("website", "UrlTemplate")

    for path, title, description in SEO_PATHS:
        SEOSettings.objects.update_or_create(
            path=path,
            defaults={"title": title, "description": description, "robots": "index,follow", "sitemap_include": True},
        )

    InstitutionCategoryConfig.objects.filter(category_key="ENGINEERING_COLLEGES").update(
        is_active=True,
        canonical_path="/colleges/engineering/",
        title="Engineering Colleges",
        heading="Engineering colleges",
        cta_url="/colleges/engineering/",
    )
    InstitutionCategoryConfig.objects.filter(category_key="MANAGEMENT_COLLEGES").update(
        is_active=True,
        canonical_path="/colleges/management/",
        title="Management Colleges",
        heading="Management colleges",
        cta_url="/colleges/management/",
    )

    UrlTemplate.objects.filter(key="engineering_listing").update(
        applicable=True,
        pattern="/colleges/engineering/",
        notes="Served by /colleges/engineering/.",
    )
    UrlTemplate.objects.filter(key="management_listing").update(
        applicable=True,
        pattern="/colleges/management/",
        notes="Served by /colleges/management/.",
    )
    for key, pattern in [
        ("compare", "/compare/"),
        ("reviews", "/reviews/"),
        ("fee_calculator", "/fee-calculator/"),
        ("guides", "/guides/"),
        ("grievance", "/grievance/"),
        ("cookies", "/cookies/"),
    ]:
        UrlTemplate.objects.update_or_create(
            key=key,
            defaults={
                "name": key.replace("_", " ").title(),
                "pattern": pattern,
                "applicable": True,
                "notes": "",
            },
        )


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0009_registry_toolbar_compare_tokens"),
        ("schools", "0028_remove_schoolgrade_school_grad_school__1462a0_idx"),
    ]

    operations = [
        migrations.CreateModel(
            name="InstitutionSEOOverride",
            fields=[
                ("override_id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("seo_title", models.CharField(blank=True, max_length=200)),
                ("meta_description", models.TextField(blank=True)),
                ("canonical_path", models.CharField(blank=True, help_text="Relative path such as /india/uttarakhand/dehradun/example-school/", max_length=500)),
                ("robots", models.CharField(blank=True, max_length=100)),
                ("open_graph", models.JSONField(blank=True, default=dict)),
                ("twitter_card", models.JSONField(blank=True, default=dict)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("school", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="cms_seo_override", to="schools.school")),
            ],
            options={
                "verbose_name": "Institution SEO override",
                "verbose_name_plural": "Institution SEO overrides",
            },
        ),
        migrations.RunPython(sync_registry, migrations.RunPython.noop),
        migrations.RunPython(seed_seo_and_colleges, migrations.RunPython.noop),
    ]