from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404

from rest_framework import filters, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import (
    AllowAny,
    BasePermission,
    IsAuthenticated,
)
from rest_framework.response import Response

from django_filters.rest_framework import DjangoFilterBackend

import django_filters

from apps.geography.models import City, Country, Location, State
from apps.schools.models import Board, School, SchoolType
from apps.users.models import User

from .models import Review, ReviewModerationEvent, ReviewReport
from .serializers import (
    ReviewCreateSerializer,
    ReviewDetailSerializer,
    ReviewListSerializer,
    PublicRatingSummarySerializer,
    SchoolRatingSummarySerializer,
)
from .services import moderate_review, record_review_count_reconciliation


class ReviewFilter(django_filters.FilterSet):
    school_type = django_filters.ModelMultipleChoiceFilter(
        field_name="school__school_types",
        queryset=SchoolType.objects.all(),
    )
    country = django_filters.ModelChoiceFilter(
        field_name="school__country",
        queryset=Country.objects.all(),
    )
    state = django_filters.ModelChoiceFilter(
        field_name="school__state",
        queryset=State.objects.all(),
    )
    city = django_filters.ModelChoiceFilter(
        field_name="school__city",
        queryset=City.objects.all(),
    )
    location = django_filters.ModelChoiceFilter(
        field_name="school__location",
        queryset=Location.objects.all(),
    )
    board = django_filters.ModelMultipleChoiceFilter(
        field_name="school__boards",
        queryset=Board.objects.all(),
    )

    class Meta:
        model = Review
        fields = [
            "school",
            "rating",
            "status",
            "is_verified",
            "country",
            "state",
            "city",
            "location",
        ]


class IsParentReviewer(BasePermission):
    message = "Only parent accounts can submit school reviews."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.ROLE_PARENT
        )


class IsSuperAdminReviewer(BasePermission):
    message = "Only a Super Admin can moderate school reviews."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.ROLE_SUPER_ADMIN
        )


class ReviewCountReconciliationSerializer(serializers.Serializer):
    school_id = serializers.UUIDField()
    previous_count = serializers.IntegerField(min_value=0)
    corrected_count = serializers.IntegerField(min_value=0)
    reason = serializers.CharField(allow_blank=False, trim_whitespace=True)
    documentation = serializers.CharField(allow_blank=False, trim_whitespace=True)


class ReviewModerationInputSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, trim_whitespace=True)


class ReviewReportInputSerializer(serializers.Serializer):
    reason = serializers.CharField(allow_blank=False, trim_whitespace=True)


class ReviewViewSet(viewsets.ModelViewSet):
    """
    School reviews & ratings.

    - Public read access to approved reviews.
    - Parents can submit one pending review per school.
    - Super Admins can only change moderation state, never submitted content.
    """

    serializer_class = ReviewDetailSerializer
    list_serializer_class = ReviewListSerializer
    lookup_field = "review_id"
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = ReviewFilter
    search_fields = ["title", "body", "author_name", "school__school_name"]
    ordering_fields = ["created_at", "rating"]
    ordering = ["-created_at"]

    def get_queryset(self):
        qs = Review.objects.select_related(
            "school",
            "school__country",
            "school__city",
            "school__state",
            "school__location",
            "user",
        ).prefetch_related("school__school_types")
        user = getattr(self.request, "user", None)

        if user is None or not user.is_authenticated:
            return qs.published()

        role = getattr(user, "role", None)
        if role in (User.ROLE_SUPER_ADMIN, User.ROLE_STAFF_ADMIN):
            return qs

        if role == User.ROLE_SCHOOL_ADMIN:
            school_id = getattr(
                getattr(user, "school_admin_profile", None),
                "school_id",
                None,
            )
            if school_id is None:
                return qs.none()
            return qs.filter(school_id=school_id)

        if role == User.ROLE_PARENT:
            return qs.filter(
                Q(status=Review.STATUS_APPROVED) | Q(user_id=user.pk)
            )

        return qs.published()

    def get_serializer_class(self):
        if self.action == "list":
            return self.list_serializer_class
        if self.action == "create":
            return ReviewCreateSerializer
        return self.serializer_class

    @action(detail=False, methods=["get"], url_path="mine")
    def mine(self, request):
        school_id = request.query_params.get("school")
        if not school_id:
            return Response(
                {"detail": "school is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        school = get_object_or_404(School, pk=school_id)
        review = Review.objects.filter(school=school, user=request.user).only("status").first()
        return Response(
            {
                "has_reviewed": review is not None,
                "status": review.status if review is not None else None,
            }
        )

    def get_permissions(self):
        if self.action in ("list", "retrieve", "summary", "public_summary"):
            return [AllowAny()]
        if self.action in ("create", "mine"):
            return [IsAuthenticated(), IsParentReviewer()]
        if self.action in ("approve", "reject", "remove", "count_reconciliation"):
            return [IsAuthenticated(), IsSuperAdminReviewer()]
        return [IsAuthenticated()]

    def get_throttles(self):
        # ScopedRateThrottle only applies a limit when a scope is set.
        self.throttle_scope = "review" if self.action == "create" else ""
        return super().get_throttles()

    def perform_create(self, serializer):
        user = self.request.user
        author_name = serializer.validated_data.get("author_name") or ""
        if not author_name:
            author_name = user.get_full_name() or user.username
        school = serializer.validated_data["school"]
        try:
            with transaction.atomic():
                serializer.save(user=user, author_name=author_name)
        except IntegrityError as error:
            if Review.objects.filter(school=school, user=user).exists():
                raise serializers.ValidationError(
                    {"school": "You have already reviewed this school."}
                ) from error
            raise

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        output = ReviewDetailSerializer(
            serializer.instance,
            context=self.get_serializer_context(),
        )
        return Response(
            output.data,
            status=status.HTTP_201_CREATED,
            headers=self.get_success_headers(output.data),
        )

    def update(self, request, *args, **kwargs):
        raise PermissionDenied("Submitted review content cannot be edited.")

    def destroy(self, request, *args, **kwargs):
        raise PermissionDenied("Submitted reviews cannot be deleted.")

    def _moderate(self, request, approved):
        input_serializer = ReviewModerationInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        review = self.get_object()
        moderated = moderate_review(
            review.pk,
            request.user,
            (
                ReviewModerationEvent.ACTION_APPROVED
                if approved
                else ReviewModerationEvent.ACTION_REJECTED
            ),
            input_serializer.validated_data.get("reason", ""),
        )
        if moderated is None:
            return Response(
                {"detail": "Only pending reviews can be moderated."},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(self.get_serializer(moderated).data)

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, review_id=None):
        return self._moderate(request, approved=True)

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, review_id=None):
        return self._moderate(request, approved=False)

    @action(detail=True, methods=["post"], url_path="remove")
    def remove(self, request, review_id=None):
        input_serializer = ReviewModerationInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        review = self.get_object()
        try:
            removed = moderate_review(
                review.pk,
                request.user,
                ReviewModerationEvent.ACTION_REMOVED,
                input_serializer.validated_data.get("reason", ""),
            )
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        if removed is None:
            return Response(
                {"detail": "This review has already been removed."},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(self.get_serializer(removed).data)

    @action(detail=True, methods=["post"], url_path="report")
    def report(self, request, review_id=None):
        input_serializer = ReviewReportInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        review = self.get_object()
        reason = input_serializer.validated_data["reason"]
        _, created = ReviewReport.objects.get_or_create(
            review=review,
            reporter=request.user,
            defaults={"reason": reason},
        )
        if not created:
            return Response(
                {"detail": "You have already reported this review."},
                status=status.HTTP_409_CONFLICT,
            )
        return Response({"reported": True}, status=status.HTTP_201_CREATED)

    @action(
        detail=False,
        methods=["post"],
        url_path="count-reconciliation",
    )
    def count_reconciliation(self, request):
        serializer = ReviewCountReconciliationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        school = get_object_or_404(
            School,
            pk=serializer.validated_data["school_id"],
        )
        try:
            audit = record_review_count_reconciliation(
                school,
                serializer.validated_data["previous_count"],
                serializer.validated_data["corrected_count"],
                serializer.validated_data["reason"],
                serializer.validated_data["documentation"],
                request.user,
            )
        except ValueError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {
                "school_id": school.pk,
                "previous_count": audit.previous_count,
                "corrected_count": audit.corrected_count,
                "reason": audit.reason,
                "documentation": audit.documentation,
                "administrator": request.user.get_username(),
                "created_at": audit.created_at,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=False,
        methods=["get"],
        url_path="summary",
        name="School rating summary",
    )
    def summary(self, request):
        """
        Aggregate rating for a school.

        GET /api/reviews/summary/?school=<school_id>
        """
        school_id = request.query_params.get("school")
        if not school_id:
            return Response(
                {"detail": "Query parameter 'school' is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        school = get_object_or_404(School, pk=school_id)
        user = request.user
        if (
            user.is_authenticated
            and getattr(user, "role", None) == User.ROLE_SCHOOL_ADMIN
        ):
            assigned_school_id = getattr(
                getattr(user, "school_admin_profile", None),
                "school_id",
                None,
            )
            if assigned_school_id != school.pk:
                return Response(
                    {"detail": "You can only view reviews for your assigned school."},
                    status=status.HTTP_403_FORBIDDEN,
                )
        published = Review.objects.filter(
            school=school,
            status=Review.STATUS_APPROVED,
        )
        aggregate = published.aggregate(review_count=Count("review_id"))
        # average is computed in Python to avoid None handling differences
        ratings = list(published.values_list("rating", flat=True))
        average = round(sum(ratings) / len(ratings), 2) if ratings else None

        distribution = {str(star): 0 for star in range(1, 6)}
        for star in ratings:
            distribution[str(star)] += 1

        category_fields = (
            "academics_rating",
            "facilities_rating",
            "safety_rating",
            "communication_rating",
        )
        category_aggregate = published.aggregate(
            **{
                key: expression
                for field in category_fields
                for key, expression in (
                    (f"{field}_average", Avg(field)),
                    (f"{field}_count", Count(field)),
                )
            }
        )
        payload = {
            "school_id": school.school_id,
            "school_name": school.school_name,
            "average_rating": average,
            "display_rating": (
                float(school.admin_display_rating)
                if school.admin_managed_rating_enabled
                else average
            ),
            "rating_admin_managed": school.admin_managed_rating_enabled,
            "review_count": aggregate["review_count"],
            "actual_review_count": aggregate["review_count"],
            "display_review_count": (
                school.admin_display_review_count
                if school.admin_managed_review_count_enabled
                else aggregate["review_count"]
            ),
            "review_count_admin_managed": school.admin_managed_review_count_enabled,
            "distribution": distribution,
            "category_ratings": {
                field: {
                    "average": (
                        round(category_aggregate[f"{field}_average"], 2)
                        if category_aggregate[f"{field}_average"] is not None
                        else None
                    ),
                    "count": category_aggregate[f"{field}_count"],
                }
                for field in category_fields
            },
        }
        return Response(SchoolRatingSummarySerializer(payload).data)

    @action(
        detail=False,
        methods=["get"],
        url_path="public-summary",
        name="Public school review summary",
    )
    def public_summary(self, request):
        """Aggregate rating across all published reviews."""
        published = self.filter_queryset(Review.objects.published()).distinct()
        aggregate = published.aggregate(
            average_rating=Avg("rating"),
            review_count=Count("review_id"),
        )
        distribution = {str(star): 0 for star in range(1, 6)}
        for row in published.values("rating").annotate(count=Count("review_id")):
            distribution[str(row["rating"])] = row["count"]
        payload = {
            "average_rating": (
                round(aggregate["average_rating"], 2)
                if aggregate["average_rating"] is not None
                else None
            ),
            "review_count": aggregate["review_count"],
            "distribution": distribution,
        }
        return Response(PublicRatingSummarySerializer(payload).data)
