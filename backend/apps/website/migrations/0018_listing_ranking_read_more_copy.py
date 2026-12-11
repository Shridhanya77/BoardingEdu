from django.db import migrations
from django.utils import timezone


def seed_ranking_read_more_copy(apps, schema_editor):
    from apps.website.text_registry import TEXT_REGISTRY

    ManagedText = apps.get_model("website", "ManagedText")
    now = timezone.now()
    keys = (
        "listing.read_more.popular.day.heading",
        "listing.read_more.popular.day.description",
        "listing.read_more.popular.boarding.heading",
        "listing.read_more.popular.boarding.description",
        "listing.read_more.popular.general.heading",
        "listing.read_more.popular.general.description",
        "listing.read_more.review_fee.day.heading",
        "listing.read_more.review_fee.day.description",
        "listing.read_more.review_fee.boarding.heading",
        "listing.read_more.review_fee.boarding.description",
        "listing.read_more.review_fee.general.heading",
        "listing.read_more.review_fee.general.description",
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
        ("website", "0017_listing_read_more_details_copy"),
    ]

    operations = [
        migrations.RunPython(seed_ranking_read_more_copy, migrations.RunPython.noop),
    ]
