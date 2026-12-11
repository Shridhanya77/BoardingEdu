from django.db import migrations, models
from django.utils import timezone


def seed_long_listing_read_more_body(apps, schema_editor):
    from apps.website.text_registry import TEXT_REGISTRY

    ManagedText = apps.get_model("website", "ManagedText")
    now = timezone.now()
    keys = (
        "listing.read_more.day.content",
        "listing.read_more.boarding.content",
        "listing.read_more.general.content",
    )
    for key in keys:
        spec = TEXT_REGISTRY[key]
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


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0018_listing_ranking_read_more_copy"),
    ]

    operations = [
        migrations.AlterField(
            model_name="managedtext",
            name="default_value",
            field=models.TextField(blank=True),
        ),
        migrations.AlterField(
            model_name="managedtext",
            name="value",
            field=models.TextField(
                blank=True,
                help_text="Override. Leave blank to use the default.",
            ),
        ),
        migrations.RunPython(
            seed_long_listing_read_more_body,
            migrations.RunPython.noop,
        ),
    ]
