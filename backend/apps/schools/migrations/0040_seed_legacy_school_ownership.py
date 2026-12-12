from django.db import migrations


def seed_existing_school_admins(apps, schema_editor):
    SchoolAdminProfile = apps.get_model("users", "SchoolAdminProfile")
    SchoolOwnership = apps.get_model("schools", "SchoolOwnership")
    database = schema_editor.connection.alias

    for profile in SchoolAdminProfile.objects.using(database).all().iterator():
        SchoolOwnership.objects.using(database).get_or_create(
            school_id=profile.school_id,
            user_id=profile.user_id,
            defaults={
                "designation": (profile.designation or "School Administrator")[:40],
                "status": "ACTIVE",
                "approval_source": "LEGACY",
                "approved_at": profile.created_at,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ("schools", "0039_schoolclaimrequest_schoolclaimdocument_and_more"),
        ("users", "0007_savedsearch_savedsearchmatch_and_more"),
    ]

    operations = [
        migrations.RunPython(seed_existing_school_admins, migrations.RunPython.noop),
    ]
