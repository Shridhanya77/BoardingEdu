from django.db import migrations, models


DEFAULTS = {
    "BOARDING_SCHOOLS": "boarding-schools",
    "DAY_SCHOOLS": "day-schools",
    "DAY_BOARDING_SCHOOLS": "day-boarding-schools",
    "ENGINEERING_COLLEGES": "engineering",
    "MANAGEMENT_COLLEGES": "management",
}


def backfill_listing_slugs(apps, schema_editor):
    InstitutionCategoryConfig = apps.get_model("website", "InstitutionCategoryConfig")
    for key, slug in DEFAULTS.items():
        InstitutionCategoryConfig.objects.filter(category_key=key).update(listing_slug=slug)


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0012_alter_institutioncategoryconfig_contact_call_label"),
    ]

    operations = [
        migrations.AddField(
            model_name="institutioncategoryconfig",
            name="listing_slug",
            field=models.SlugField(
                blank=True,
                help_text="Trailing URL segment for typed listings (e.g. boarding-schools or schools).",
                max_length=48,
            ),
        ),
        migrations.RunPython(backfill_listing_slugs, migrations.RunPython.noop),
    ]