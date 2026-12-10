from datetime import timedelta

from celery import shared_task
from django.db import transaction
from django.utils import timezone

from .engagement import recalculate_school_popularity
from .models import (
    FeaturedPromotion,
    FeaturedPromotionHistory,
    SchoolEngagement,
    SchoolPopularityConfig,
)


@shared_task
def refresh_school_popularity():
    now = timezone.now()
    school_count = recalculate_school_popularity(now=now)
    config, _ = SchoolPopularityConfig.objects.get_or_create(config_id=1)
    deleted_events, _ = SchoolEngagement.objects.filter(
        occurred_at__lt=now - timedelta(days=config.rolling_window_days),
    ).delete()
    return {"schools_updated": school_count, "expired_events_removed": deleted_events}


@shared_task
def deactivate_expired_promotions():
    today = timezone.localdate()
    deactivated = 0
    with transaction.atomic():
        promotions = (
            FeaturedPromotion.objects.select_for_update(of=("self",))
            .filter(is_active=True, ends_on__lt=today)
            .select_related("school", "package")
        )
        for promotion in promotions:
            previous_configuration = promotion.configuration_snapshot()
            promotion.is_active = False
            promotion.save(update_fields=["is_active", "updated_at"])
            new_configuration = promotion.configuration_snapshot()
            FeaturedPromotionHistory.objects.create(
                promotion=promotion,
                school=promotion.school,
                package=promotion.package,
                package_name=promotion.package.package_name if promotion.package_id else "",
                campaign_name=promotion.campaign_name,
                reach_target=promotion.reach_target,
                campaign_notes=promotion.campaign_notes,
                heading=promotion.heading,
                description=promotion.description,
                highlights=promotion.highlights,
                banner_url=promotion.banner_url,
                label=promotion.label,
                payment_status=promotion.payment_status,
                priority=promotion.priority,
                featured_placement_enabled=promotion.featured_placement_enabled,
                sponsored_placement_enabled=promotion.sponsored_placement_enabled,
                homepage_featured_enabled=promotion.homepage_featured_enabled,
                listing_pages_enabled=promotion.listing_pages_enabled,
                promotional_banner_enabled=promotion.promotional_banner_enabled,
                sponsored_section_enabled=promotion.sponsored_section_enabled,
                search_results_enabled=promotion.search_results_enabled,
                sponsored_badge_enabled=promotion.sponsored_badge_enabled,
                is_active=promotion.is_active,
                starts_on=promotion.starts_on,
                ends_on=promotion.ends_on,
                previous_configuration=previous_configuration,
                new_configuration=new_configuration,
            )
            deactivated += 1
    return {"promotions_deactivated": deactivated}
