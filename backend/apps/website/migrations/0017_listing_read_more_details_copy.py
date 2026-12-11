from django.db import migrations
from django.utils import timezone


def seed_read_more_details_copy(apps, schema_editor):
    from apps.website.text_registry import TEXT_REGISTRY

    ManagedText = apps.get_model("website", "ManagedText")
    now = timezone.now()
    keys = (
        "listing.read_more.details.section_label",
        "listing.read_more.details.overview_heading",
        "listing.read_more.details.overview",
        "listing.read_more.details.filters_heading",
        "listing.read_more.details.filters_empty",
        "listing.read_more.details.popular_heading",
        "listing.read_more.details.rankings_heading",
        "listing.read_more.details.rankings_copy",
        "listing.read_more.details.admissions_copy",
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
        ("website", "0016_listing_read_more_copy"),
    ]

    operations = [
        migrations.RunPython(seed_read_more_details_copy, migrations.RunPython.noop),
    ]
