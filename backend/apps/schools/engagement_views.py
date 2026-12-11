from datetime import timedelta

from django.db.models import Avg, Count, Max, Q
from django.utils import timezone

from rest_framework import serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.reviews.models import Review, ReviewReport
from apps.users.models import User
from .engagement import correct_historical_view_baseline, record_promotional_reach
from .models import (
    FeaturedPromotion,
    School,
    SchoolEngagement,
    SchoolViewCountBaseline,
)
from .engagement import (
    PUBLIC_ENGAGEMENT_EVENTS,
    attach_visitor_cookie,
    record_school_engagement,
)
from .querysets import public_school_queryset
from .throttles import SchoolEngagementIPThrottle, SchoolEngagementVisitorThrottle


class IsSuperAdmin(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (
                user.is_superuser
                or getattr(user, "role", None) == User.ROLE_SUPER_ADMIN
            )
        )


class SchoolEngagementInputSerializer(serializers.Serializer):
    school_id = serializers.UUIDField()
    event_type = serializers.ChoiceField(choices=PUBLIC_ENGAGEMENT_EVENTS)


class SchoolEngagementView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [SchoolEngagementVisitorThrottle, SchoolEngagementIPThrottle]

    def post(self, request):
        serializer = SchoolEngagementInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        school = public_school_queryset().filter(
            pk=serializer.validated_data["school_id"],
        ).first()
        if school is None:
            return Response({"detail": "School not found."}, status=404)

        result = record_school_engagement(
            school,
            serializer.validated_data["event_type"],
            request,
        )
        response = Response({"recorded": result.created})
        return attach_visitor_cookie(response, result.visitor_cookie)


class PromotionReachInputSerializer(serializers.Serializer):
    school_id = serializers.UUIDField()
    placement = serializers.ChoiceField(choices=FeaturedPromotion.PLACEMENT_CHOICES)


class PromotionReachView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [SchoolEngagementVisitorThrottle, SchoolEngagementIPThrottle]

    def post(self, request):
        serializer = PromotionReachInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        school = public_school_queryset().filter(
            pk=serializer.validated_data["school_id"],
        ).first()
        if school is None:
            return Response({"detail": "School not found."}, status=404)
        promotion = FeaturedPromotion.objects.filter(school=school).first()
        if promotion is None or not promotion.supports_placement(
            serializer.validated_data["placement"]
        ):
            return Response({"recorded": False})

        result = record_promotional_reach(
            promotion,
            serializer.validated_data["placement"],
            request,
        )
        response = Response({"recorded": result.created})
        return attach_visitor_cookie(response, result.visitor_cookie)


class ViewCountCorrectionSerializer(serializers.Serializer):
    corrected_baseline = serializers.IntegerField(min_value=0)
    reason = serializers.CharField(allow_blank=False, trim_whitespace=True)
    documentation = serializers.CharField(allow_blank=False, trim_whitespace=True)


class SchoolEngagementAdminPagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 100


class SchoolEngagementManagementView(APIView):
    permission_classes = [IsSuperAdmin]
    pagination_class = SchoolEngagementAdminPagination

    def get(self, request):
        now = timezone.now()
        local_now = timezone.localtime(now)
        day_start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_start = now - timedelta(days=7)
        month_start = now - timedelta(days=30)
        paginator = self.pagination_class()
        schools_page = paginator.paginate_queryset(
            School.objects.select_related("count_display_updated_by").order_by(
                "school_name"
            ),
            request,
            view=self,
        )
        school_ids = [school.pk for school in schools_page]
        view_stats = {
            row["school_id"]: row
            for row in SchoolEngagement.objects.filter(
                school_id__in=school_ids,
                event_type=SchoolEngagement.EVENT_SCHOOL_VIEW,
            )
            .values("school_id")
            .annotate(
                actual_tracked_views=Count("event_id"),
                daily_views=Count("event_id", filter=Q(occurred_at__gte=day_start)),
                weekly_views=Count("event_id", filter=Q(occurred_at__gte=week_start)),
                monthly_views=Count("event_id", filter=Q(occurred_at__gte=month_start)),
                last_viewed=Max("occurred_at"),
            )
        }
        review_stats = {
            row["school_id"]: row
            for row in Review.objects.filter(school_id__in=school_ids)
            .values("school_id")
            .annotate(
                average_rating=Avg(
                    "rating",
                    filter=Q(status=Review.STATUS_APPROVED),
                ),
                published_reviews=Count(
                    "review_id",
                    filter=Q(status=Review.STATUS_APPROVED),
                ),
                verified_reviews=Count(
                    "review_id",
                    filter=Q(status=Review.STATUS_APPROVED, is_verified=True),
                ),
                pending_reviews=Count(
                    "review_id",
                    filter=Q(status=Review.STATUS_PENDING),
                ),
                rejected_reviews=Count(
                    "review_id",
                    filter=Q(status=Review.STATUS_REJECTED),
                ),
            )
        }
        promotions = {
            promotion.school_id: promotion
            for promotion in FeaturedPromotion.objects.filter(
                school_id__in=school_ids,
            ).select_related("package")
        }
        report_stats = dict(
            ReviewReport.objects.filter(
                review__school_id__in=school_ids,
                resolved_at__isnull=True,
            )
            .values("review__school_id")
            .annotate(total=Count("review", distinct=True))
            .values_list("review__school_id", "total")
        )
        baselines = dict(
            SchoolViewCountBaseline.objects.filter(school_id__in=school_ids)
            .values_list("school_id", "baseline_count")
        )
        results = []
        for school in schools_page:
            views = view_stats.get(school.pk, {})
            reviews = review_stats.get(school.pk, {})
            promotion = promotions.get(school.pk)
            historical = baselines.get(school.pk, 0)
            tracked = views.get("actual_tracked_views", 0)
            actual_reviews = reviews.get("published_reviews", 0)
            actual_views = tracked + historical
            results.append(
                {
                    "school_id": school.pk,
                    "school_name": school.school_name,
                    "school_logo_url": school.school_logo_url,
                    "actual_tracked_views": tracked,
                    "historical_imported_views": historical,
                    "total_verified_views": actual_views,
                    "actual_review_count": actual_reviews,
                    "display_review_count": (
                        school.admin_display_review_count
                        if school.admin_managed_review_count_enabled
                        else actual_reviews
                    ),
                    "review_count_admin_managed": (
                        school.admin_managed_review_count_enabled
                    ),
                    "actual_view_count": actual_views,
                    "display_view_count": (
                        school.admin_display_view_count
                        if school.admin_managed_view_count_enabled
                        else actual_views
                    ),
                    "view_count_admin_managed": (
                        school.admin_managed_view_count_enabled
                    ),
                    "actual_average_rating": (
                        round(reviews["average_rating"], 2)
                        if reviews.get("average_rating") is not None
                        else None
                    ),
                    "display_rating": (
                        float(school.admin_display_rating)
                        if school.admin_managed_rating_enabled
                        else (
                            round(reviews["average_rating"], 2)
                            if reviews.get("average_rating") is not None
                            else None
                        )
                    ),
                    "rating_admin_managed": school.admin_managed_rating_enabled,
                    "count_display_updated_by": (
                        school.count_display_updated_by.get_username()
                        if school.count_display_updated_by
                        else None
                    ),
                    "count_display_updated_at": school.count_display_updated_at,
                    "daily_views": views.get("daily_views", 0),
                    "weekly_views": views.get("weekly_views", 0),
                    "monthly_views": views.get("monthly_views", 0),
                    "last_viewed": views.get("last_viewed"),
                    "average_rating": (
                        round(reviews["average_rating"], 2)
                        if reviews.get("average_rating") is not None
                        else None
                    ),
                    "published_reviews": reviews.get("published_reviews", 0),
                    "verified_reviews": reviews.get("verified_reviews", 0),
                    "pending_reviews": reviews.get("pending_reviews", 0),
                    "rejected_reviews": reviews.get("rejected_reviews", 0),
                    "reported_reviews": report_stats.get(school.pk, 0),
                    "promotion": (
                        {
                            "campaign_id": promotion.promotion_id,
                            "campaign_name": promotion.campaign_name,
                            "package_id": promotion.package_id,
                            "package_name": (
                                promotion.package.package_name
                                if promotion.package_id
                                else ""
                            ),
                            "reach_target": promotion.reach_target,
                            "reach_count": promotion.reach_count,
                            "campaign_notes": promotion.campaign_notes,
                            "label": promotion.label,
                            "payment_status": promotion.payment_status,
                            "priority": promotion.priority,
                            "featured_placement_enabled": (
                                promotion.featured_placement_enabled
                            ),
                            "sponsored_placement_enabled": (
                                promotion.sponsored_placement_enabled
                            ),
                            "homepage_featured_enabled": (
                                promotion.homepage_featured_enabled
                            ),
                            "listing_pages_enabled": promotion.listing_pages_enabled,
                            "promotional_banner_enabled": (
                                promotion.promotional_banner_enabled
                            ),
                            "sponsored_section_enabled": (
                                promotion.sponsored_section_enabled
                            ),
                            "search_results_enabled": (
                                promotion.search_results_enabled
                            ),
                            "sponsored_badge_enabled": (
                                promotion.sponsored_badge_enabled
                            ),
                            "is_active": promotion.is_active,
                            "starts_on": promotion.starts_on,
                            "ends_on": promotion.ends_on,
                        }
                        if promotion
                        else None
                    ),
                }
            )
        return paginator.get_paginated_response(results)


class SchoolViewCountBaselineCorrectionView(APIView):
    permission_classes = [IsSuperAdmin]

    def post(self, request, school_id):
        serializer = ViewCountCorrectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        school = School.objects.filter(pk=school_id).first()
        if school is None:
            return Response({"detail": "School not found."}, status=404)
        audit = correct_historical_view_baseline(
            school,
            serializer.validated_data["corrected_baseline"],
            serializer.validated_data["reason"],
            serializer.validated_data["documentation"],
            request.user,
        )
        return Response(
            {
                "school_id": school.pk,
                "previous_total": audit.previous_total,
                "corrected_total": audit.corrected_total,
                "reason": audit.reason,
                "documentation": audit.documentation,
                "administrator": request.user.get_username(),
                "created_at": audit.created_at,
            }
        )
