from django.db import migrations, models


NOTIFICATION_TEMPLATES = [
    (
        "admission_enquiry_confirmation",
        "Admission enquiry confirmation",
        "Your enquiry has been submitted",
        ["heading", "body", "action_label", "action_url", "unsubscribe_url", "site_name", "support_email"],
    ),
    (
        "school_admission_enquiry",
        "School admission enquiry",
        "New parent enquiry received",
        ["heading", "body", "action_label", "action_url", "unsubscribe_url", "site_name", "support_email"],
    ),
    (
        "platform_admission_enquiry",
        "BoardingEdu admission enquiry",
        "New parent enquiry",
        ["heading", "body", "action_label", "action_url", "unsubscribe_url", "site_name", "support_email"],
    ),
    (
        "password_reset",
        "Password reset",
        "Reset your BoardingEdu password",
        ["heading", "body", "action_label", "action_url", "unsubscribe_url", "site_name", "support_email"],
    ),
    (
        "password_reset_notification",
        "Password reset notification",
        "Password reset requested",
        ["heading", "body", "action_label", "action_url", "unsubscribe_url", "site_name", "support_email"],
    ),
    (
        "school_admin_notification",
        "School admin notification",
        "School account notification",
        ["heading", "body", "action_label", "action_url", "unsubscribe_url", "site_name", "support_email"],
    ),
    (
        "school_staff_notification",
        "School staff notification",
        "School staff account notification",
        ["heading", "body", "action_label", "action_url", "unsubscribe_url", "site_name", "support_email"],
    ),
    (
        "parent_account_notification",
        "Parent account notification",
        "Parent account notification",
        ["heading", "body", "action_label", "action_url", "unsubscribe_url", "site_name", "support_email"],
    ),
    (
        "saved_search_alert",
        "Saved search alert",
        "New schools match your saved search",
        ["heading", "body", "action_label", "action_url", "unsubscribe_url", "site_name", "support_email"],
    ),
    (
        "admission_opening_alert",
        "Admission opening alert",
        "A shortlisted school opened admissions",
        ["heading", "body", "action_label", "action_url", "unsubscribe_url", "site_name", "support_email"],
    ),
]


def seed_notification_templates(apps, schema_editor):
    EmailTemplate = apps.get_model("website", "EmailTemplate")
    for key, name, subject, variables in NOTIFICATION_TEMPLATES:
        EmailTemplate.objects.update_or_create(
            key=key,
            defaults={
                "name": name,
                "subject": subject,
                "sender_name": "BoardingEdu",
                "text_content": "{body}",
                "html_content": "<h1>{heading}</h1><p>{body}</p>",
                "variables": variables,
                "status": "PUBLISHED",
            },
        )


def unseed_notification_templates(apps, schema_editor):
    EmailTemplate = apps.get_model("website", "EmailTemplate")
    EmailTemplate.objects.filter(
        key__in=[template[0] for template in NOTIFICATION_TEMPLATES],
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("website", "0014_school_first_profile_url"),
    ]

    operations = [
        migrations.AddField(
            model_name="emailtemplate",
            name="recipient_override",
            field=models.EmailField(
                blank=True,
                help_text="Optional fixed recipient. Leave blank to use the normal parent, school, or platform recipient routing.",
            ),
        ),
        migrations.RunPython(seed_notification_templates, unseed_notification_templates),
    ]
