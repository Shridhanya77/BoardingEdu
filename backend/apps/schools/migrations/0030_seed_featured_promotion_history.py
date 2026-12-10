from django.db import migrations


def create_initial_promotion_history(apps, schema_editor):
    FeaturedPromotion = apps.get_model("schools", "FeaturedPromotion")
    FeaturedPromotionHistory = apps.get_model("schools", "FeaturedPromotionHistory")
    database = schema_editor.connection.alias
    records = [
        FeaturedPromotionHistory(
            promotion_id=promotion.pk,
            school_id=promotion.school_id,
            campaign_name=promotion.campaign_name,
            heading=promotion.heading,
            description=promotion.description,
            highlights=promotion.highlights,
            banner_url=promotion.banner_url,
            label=promotion.label,
            payment_status=promotion.payment_status,
            priority=promotion.priority,
            is_active=promotion.is_active,
            starts_on=promotion.starts_on,
            ends_on=promotion.ends_on,
            recorded_at=promotion.updated_at,
        )
        for promotion in FeaturedPromotion.objects.using(database).all().iterator()
    ]
    FeaturedPromotionHistory.objects.using(database).bulk_create(records, batch_size=500)


class Migration(migrations.Migration):
    dependencies = [
        ("schools", "0031_featuredpromotionhistory_banner_url_and_more"),
    ]

    operations = [
        migrations.RunPython(
            create_initial_promotion_history,
            migrations.RunPython.noop,
        ),
    ]
