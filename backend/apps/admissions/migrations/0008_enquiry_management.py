import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("admissions", "0007_counsellingrequest_workflow"),
        ("schools", "0033_promotionpackage_featuredpromotion_campaign_notes_and_more"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name="admissionenquiry",
            name="source",
            field=models.CharField(
                choices=[
                    ("WEBSITE", "Website"),
                    ("SCHOOL_DETAIL", "School detail page"),
                    ("LISTING", "Listing page"),
                    ("GOOGLE", "Google"),
                    ("REFERENCE", "Reference"),
                    ("EXPO", "Expo"),
                    ("OTHER", "Other"),
                ],
                default="WEBSITE",
                max_length=30,
            ),
        ),
        migrations.AlterField(
            model_name="admissionenquiry",
            name="status",
            field=models.CharField(
                choices=[
                    ("NEW", "New"),
                    ("CONTACTED", "Contacted"),
                    ("ASSIGNED", "Assigned"),
                    ("IN_PROGRESS", "In Progress"),
                    ("CALL_BACK", "Call Back Scheduled"),
                    ("CONVERTED", "Converted"),
                    ("CLOSED", "Closed"),
                    ("CLOSED_LOST", "Closed - No Interest"),
                    ("SPAM", "Spam"),
                ],
                db_index=True,
                default="NEW",
                max_length=20,
            ),
        ),
        migrations.CreateModel(
            name="EnquiryInternalNote",
            fields=[
                ("note_id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("body", models.TextField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "author",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="enquiry_notes",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "enquiry",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="internal_notes",
                        to="admissions.admissionenquiry",
                    ),
                ),
            ],
            options={
                "db_table": "enquiry_internal_notes",
                "ordering": ["created_at"],
            },
        ),
        migrations.CreateModel(
            name="EnquiryAccessEvent",
            fields=[
                ("event_id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                (
                    "action",
                    models.CharField(
                        choices=[
                            ("LIST", "List"),
                            ("VIEW", "View"),
                            ("CONTACT_REVEAL", "Contact details revealed"),
                            ("STATUS_UPDATE", "Status update"),
                            ("NOTE", "Note"),
                            ("EXPORT", "Export"),
                        ],
                        db_index=True,
                        max_length=32,
                    ),
                ),
                ("details", models.CharField(blank=True, max_length=200)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "actor",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="enquiry_access_events",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "enquiry",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="access_events",
                        to="admissions.admissionenquiry",
                    ),
                ),
                (
                    "school",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="enquiry_access_events",
                        to="schools.school",
                    ),
                ),
            ],
            options={
                "db_table": "enquiry_access_events",
                "ordering": ["-created_at"],
                "indexes": [
                    models.Index(fields=["school", "action", "created_at"], name="enquiry_acc_school_action_idx"),
                ],
            },
        ),
    ]
