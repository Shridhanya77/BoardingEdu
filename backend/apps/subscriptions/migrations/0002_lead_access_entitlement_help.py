from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("subscriptions", "0001_lead_subscription"),
    ]

    operations = [
        migrations.AlterField(
            model_name="subscriptionplan",
            name="lead_access",
            field=models.BooleanField(
                default=True,
                help_text=(
                    "Entitlement view_parent_contact_details. When enabled, an active "
                    "subscription reveals parent phone numbers and email addresses."
                ),
            ),
        ),
    ]
