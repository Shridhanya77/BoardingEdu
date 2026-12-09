from django.db import migrations, models


def backfill_contact_label(apps, schema_editor):
    InstitutionCategoryConfig = apps.get_model("website", "InstitutionCategoryConfig")
    InstitutionCategoryConfig.objects.filter(contact_call_label="").update(
        contact_call_label="Call for Admission",
    )


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0010_institution_seo_colleges_registry"),
    ]

    operations = [
        migrations.AddField(
            model_name="institutioncategoryconfig",
            name="contact_call_label",
            field=models.CharField(
                blank=True,
                default="Call for Admission",
                help_text='Shown before the phone number, e.g. "Call for Admission: 9999999999".',
                max_length=40,
            ),
        ),
        migrations.RunPython(backfill_contact_label, migrations.RunPython.noop),
    ]