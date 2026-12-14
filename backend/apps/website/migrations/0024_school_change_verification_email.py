from django.db import migrations


def seed_school_change_verification_email(apps, schema_editor):
    EmailTemplate = apps.get_model("website", "EmailTemplate")
    EmailTemplate.objects.get_or_create(
        key="school_change_verification",
        defaults={
            "name": "School change verification",
            "subject": "Confirm a school change in {site_name}",
            "text_content": (
                "Your school change verification code is {otp_code}. "
                "It expires in {expiry_minutes} minutes. Enter it in your school admin workspace."
            ),
            "html_content": (
                "<p>Your school change verification code is <strong>{otp_code}</strong>.</p>"
                "<p>It expires in {expiry_minutes} minutes. Enter it in your school admin workspace.</p>"
            ),
            "variables": [
                "user_name",
                "user_email",
                "otp_code",
                "site_name",
                "site_url",
                "support_email",
                "expiry_minutes",
            ],
            "status": "PUBLISHED",
            "sender_name": "BoardingEdu",
        },
    )


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0023_seosettings_listing_academic_year_and_more"),
    ]

    operations = [
        migrations.RunPython(seed_school_change_verification_email, migrations.RunPython.noop),
    ]
