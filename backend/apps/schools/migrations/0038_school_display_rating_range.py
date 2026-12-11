from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    dependencies = [
        ("schools", "0037_school_admin_managed_rating"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="school",
            constraint=models.CheckConstraint(
                condition=Q(admin_display_rating__gte=0)
                & Q(admin_display_rating__lte=5),
                name="school_admin_display_rating_range",
            ),
        ),
    ]
