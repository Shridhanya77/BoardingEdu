from django.db import migrations
from django.utils import timezone


def seed_school_claim_style_tokens(apps, schema_editor):
    from apps.website.text_registry import TEXT_REGISTRY

    ManagedText = apps.get_model("website", "ManagedText")
    now = timezone.now()
    keys = (
        "profile.claim.eyebrow",
        "profile.claim.note",
        "profile.claim.unavailable",
        "profile.claim.color.surface",
        "profile.claim.color.border",
        "profile.claim.color.heading",
        "profile.claim.color.body",
        "profile.claim.color.icon_bg",
        "profile.claim.color.icon",
        "profile.claim.color.button_bg",
        "profile.claim.color.button_text",
        "profile.claim.color.button_hover",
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
        ("website", "0020_school_claim_text_tokens"),
    ]

    operations = [
        migrations.RunPython(
            seed_school_claim_style_tokens,
            migrations.RunPython.noop,
        ),
    ]
