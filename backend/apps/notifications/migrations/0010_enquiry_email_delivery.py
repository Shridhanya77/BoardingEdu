import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("admissions", "0008_enquiry_management"),
        ("notifications", "0009_remove_adminpanelnotification_admin_panel_notif_user_id_idx_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="emaildelivery",
            name="enquiry",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="email_deliveries",
                to="admissions.admissionenquiry",
            ),
        ),
        migrations.AddField(
            model_name="emaildelivery",
            name="audience",
            field=models.CharField(blank=True, db_index=True, max_length=20),
        ),
        migrations.AddField(
            model_name="emaildelivery",
            name="attempt_count",
            field=models.PositiveSmallIntegerField(default=0),
        ),
        migrations.AddConstraint(
            model_name="emaildelivery",
            constraint=models.UniqueConstraint(
                condition=models.Q(enquiry__isnull=False),
                fields=("enquiry", "recipient", "notification_type"),
                name="uniq_enquiry_notification_recipient",
            ),
        ),
    ]
