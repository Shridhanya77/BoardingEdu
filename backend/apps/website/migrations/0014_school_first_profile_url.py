from django.db import migrations


OLD_PATTERN = "/{country}/{state}/{city}/{slug}/"
NEW_PATTERN = "/{slug}/{city}/{state}/{country}/"


def use_school_first_pattern(apps, schema_editor):
    UrlTemplate = apps.get_model("website", "UrlTemplate")
    UrlTemplate.objects.filter(key="school_detail", pattern=OLD_PATTERN).update(
        pattern=NEW_PATTERN,
    )


def restore_geography_first_pattern(apps, schema_editor):
    UrlTemplate = apps.get_model("website", "UrlTemplate")
    UrlTemplate.objects.filter(key="school_detail", pattern=NEW_PATTERN).update(
        pattern=OLD_PATTERN,
    )


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0013_institution_listing_slug"),
    ]

    operations = [
        migrations.RunPython(use_school_first_pattern, restore_geography_first_pattern),
    ]
