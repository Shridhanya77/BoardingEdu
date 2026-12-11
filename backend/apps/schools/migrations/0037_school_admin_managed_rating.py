import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("schools", "0036_alter_school_admin_display_review_count_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="school",
            name="admin_display_rating",
            field=models.DecimalField(
                decimal_places=1,
                default=0,
                help_text="Used only where a school rating is displayed while admin management is enabled.",
                max_digits=2,
                validators=[
                    django.core.validators.MinValueValidator(0),
                    django.core.validators.MaxValueValidator(5),
                ],
                verbose_name="Admin-managed display rating",
            ),
        ),
        migrations.AddField(
            model_name="school",
            name="admin_managed_rating_enabled",
            field=models.BooleanField(
                default=False,
                help_text="Where ratings are shown, this value is labeled as an admin-managed display rating.",
                verbose_name="Enable admin-managed display rating",
            ),
        ),
        migrations.AddField(
            model_name="schoolcountdisplayaudit",
            name="new_rating",
            field=models.DecimalField(decimal_places=1, default=0, max_digits=2),
        ),
        migrations.AddField(
            model_name="schoolcountdisplayaudit",
            name="new_rating_enabled",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="schoolcountdisplayaudit",
            name="previous_rating",
            field=models.DecimalField(decimal_places=1, default=0, max_digits=2),
        ),
        migrations.AddField(
            model_name="schoolcountdisplayaudit",
            name="previous_rating_enabled",
            field=models.BooleanField(default=False),
        ),
    ]
