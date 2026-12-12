from django.db import migrations
from django.utils import timezone


def seed_school_claim_text_tokens(apps, schema_editor):
    from apps.website.text_registry import TEXT_REGISTRY

    ManagedText = apps.get_model("website", "ManagedText")
    now = timezone.now()
    keys = (
        "profile.claim.enabled",
        "profile.claim.heading",
        "profile.claim.description",
        "profile.claim.button",
        "profile.claim.pending",
        "profile.claim.verified",
        "profile.claim.contact",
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
        ("website", "0019_long_listing_read_more_body"),
    ]

    operations = [
        migrations.RunPython(
            seed_school_claim_text_tokens,
            migrations.RunPython.noop,
        ),
    ]
