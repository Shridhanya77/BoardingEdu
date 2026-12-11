from django.db import migrations
from django.utils import timezone


def seed_read_more_copy(apps, schema_editor):
    from apps.website.text_registry import TEXT_REGISTRY

    ManagedText = apps.get_model("website", "ManagedText")
    now = timezone.now()
    keys = (
        "listing.read_more.day.heading",
        "listing.read_more.day.description",
        "listing.read_more.boarding.heading",
        "listing.read_more.boarding.description",
        "listing.read_more.general.heading",
        "listing.read_more.general.description",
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
        ("website", "0015_email_template_recipient_override_and_notifications"),
    ]

    operations = [
        migrations.RunPython(seed_read_more_copy, migrations.RunPython.noop),
    ]
