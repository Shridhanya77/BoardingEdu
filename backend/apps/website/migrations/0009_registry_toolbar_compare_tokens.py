from django.db import migrations
from django.utils import timezone


def sync_registry(apps, schema_editor):
    from apps.website.text_registry import TEXT_REGISTRY

    ManagedText = apps.get_model("website", "ManagedText")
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
            row.label = spec.label
            row.group = spec.group
            row.field_type = spec.field_type
            row.default_value = spec.default
            row.max_characters = spec.limit
            row.save(update_fields=["label", "group", "field_type", "default_value", "max_characters"])


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0008_override_defaults_and_registry"),
    ]

    operations = [
        migrations.RunPython(sync_registry, migrations.RunPython.noop),
    ]