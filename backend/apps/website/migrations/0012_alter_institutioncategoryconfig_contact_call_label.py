from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0011_category_contact_call_label"),
    ]

    operations = [
        migrations.AlterField(
            model_name="institutioncategoryconfig",
            name="contact_call_label",
            field=models.CharField(
                blank=True,
                default="Call for Admission",
                help_text="Shown before the phone number (max 40 characters on save).",
                max_length=80,
            ),
        ),
    ]