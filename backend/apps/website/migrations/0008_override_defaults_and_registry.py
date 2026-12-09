from django.db import migrations, models
from django.utils import timezone


def sync_registry(apps, schema_editor):
    from apps.website.text_registry import TEXT_REGISTRY

    ManagedText = apps.get_model("website", "ManagedText")
    PageSection = apps.get_model("website", "PageSection")
    now = timezone.now()

    for key, spec in TEXT_REGISTRY.items():
        row, created = ManagedText.objects.get_or_create(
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
        if not created:
            effective = (row.value or "").strip() or (row.default_value or "").strip() or spec.default
            row.label = spec.label
            row.group = spec.group
            row.field_type = spec.field_type
            row.default_value = spec.default
            row.max_characters = spec.limit
            row.value = effective if effective != spec.default else ""
            row.save()

    for section in PageSection.objects.all():
        changed = False
        if not section.default_title and section.title:
            section.default_title = section.title
            changed = True
        if not section.default_subtitle and section.subtitle:
            section.default_subtitle = section.subtitle
            changed = True
        if not section.default_content and section.content:
            section.default_content = section.content
            changed = True
        if not section.default_background_color and section.background_color:
            section.default_background_color = section.background_color
            changed = True
        if changed:
            section.save()


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0007_theme_and_homepage_sections"),
    ]

    operations = [
        migrations.AddField(
            model_name="managedtext",
            name="default_value",
            field=models.CharField(blank=True, max_length=500),
        ),
        migrations.AddField(
            model_name="managedtext",
            name="field_type",
            field=models.CharField(
                choices=[("TEXT", "Text"), ("COLOR", "Colour")],
                default="TEXT",
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name="pagesection",
            name="default_background_color",
            field=models.CharField(blank=True, max_length=20),
        ),
        migrations.AddField(
            model_name="pagesection",
            name="default_content",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="pagesection",
            name="default_subtitle",
            field=models.CharField(blank=True, max_length=500),
        ),
        migrations.AddField(
            model_name="pagesection",
            name="default_title",
            field=models.CharField(blank=True, max_length=240),
        ),
        migrations.AlterField(
            model_name="managedtext",
            name="max_characters",
            field=models.PositiveSmallIntegerField(default=80, editable=False),
        ),
        migrations.RunPython(sync_registry, migrations.RunPython.noop),
    ]