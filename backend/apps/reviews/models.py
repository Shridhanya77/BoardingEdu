import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Avg, Count, Q


class ReviewQuerySet(models.QuerySet):
    def published(self):
        return self.filter(status=Review.STATUS_APPROVED)

    def for_school(self, school):
        return self.filter(school=school)

    def with_stats(self):
        return self.aggregate(
            average_rating=Avg("rating"),
            review_count=Count("review_id"),
        )


class Review(models.Model):
    """A parent's rating + written review for a specific school."""

    STATUS_PENDING = "PENDING"
    STATUS_APPROVED = "APPROVED"
    STATUS_PUBLISHED = STATUS_APPROVED
    STATUS_REJECTED = "REJECTED"
    STATUS_REMOVED = "REMOVED"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending Moderation"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
        (STATUS_REMOVED, "Removed by administrator"),
    ]

    review_id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    school = models.ForeignKey(
        "schools.School",
        on_delete=models.CASCADE,
        related_name="reviews",
        db_column="school_id",
        null=False,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="reviews",
        db_column="user_id",
        null=True,
        blank=True,
    )
    author_name = models.CharField(
        max_length=120,
        blank=True,
        help_text="Display name shown publicly (defaults to the reviewer's name).",
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="Star rating from 1 (poor) to 5 (excellent).",
    )
    academics_rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        null=True,
        blank=True,
        help_text="Optional parent rating for academics and teaching.",
    )
    facilities_rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        null=True,
        blank=True,
        help_text="Optional parent rating for facilities and campus.",
    )
    safety_rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        null=True,
        blank=True,
        help_text="Optional parent rating for safety and wellbeing.",
    )
    communication_rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        null=True,
        blank=True,
        help_text="Optional parent rating for communication and admissions.",
    )
    title = models.CharField(max_length=200, blank=True)
    body = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
    )
    is_verified = models.BooleanField(
        default=False,
        help_text="Marks reviews from verified parents/admission enquiries.",
    )
    moderated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="moderated_reviews",
        null=True,
        blank=True,
        editable=False,
    )
    moderated_at = models.DateTimeField(null=True, blank=True, editable=False)
    school_response = models.TextField(blank=True)
    school_response_at = models.DateTimeField(null=True, blank=True)
    school_response_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="school_review_responses",
        null=True,
        blank=True,
        editable=False,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ReviewQuerySet.as_manager()

    class Meta:
        db_table = "reviews"
        ordering = ["-created_at"]
        verbose_name = "Review"
        verbose_name_plural = "Reviews"
        constraints = [
            models.UniqueConstraint(
                fields=["school", "user"],
                condition=Q(user__isnull=False),
                name="uq_review_school_user",
            ),
            models.CheckConstraint(
                check=Q(rating__gte=1) & Q(rating__lte=5),
                name="ck_review_rating_range",
            ),
        ]
        indexes = [
            models.Index(fields=["school", "status", "-created_at"]),
        ]

    def __str__(self):
        return f"{self.rating}★ — {self.school.school_name}"

    @property
    def display_name(self):
        if self.author_name:
            return self.author_name
        if self.user_id:
            full_name = self.user.get_full_name()
            return full_name or self.user.username
        return "Anonymous"


class ReviewReport(models.Model):
    review = models.ForeignKey(
        Review,
        on_delete=models.PROTECT,
        related_name="reports",
    )
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="review_reports",
    )
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_review_reports",
    )

    class Meta:
        db_table = "review_reports"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["review", "reporter"],
                condition=Q(reporter__isnull=False),
                name="uq_review_report_by_user",
            )
        ]
        indexes = [models.Index(fields=["review", "resolved_at"])]


class ReviewModerationEvent(models.Model):
    ACTION_APPROVED = "APPROVED"
    ACTION_REJECTED = "REJECTED"
    ACTION_REMOVED = "REMOVED"
    ACTION_CHOICES = [
        (ACTION_APPROVED, "Approved"),
        (ACTION_REJECTED, "Rejected"),
        (ACTION_REMOVED, "Removed"),
    ]

    review = models.ForeignKey(
        Review,
        on_delete=models.PROTECT,
        related_name="moderation_history",
    )
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    reason = models.TextField(blank=True)
    administrator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="review_moderation_events",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "review_moderation_events"
        ordering = ["-created_at"]


class ReviewCountAudit(models.Model):
    school = models.ForeignKey(
        "schools.School",
        on_delete=models.PROTECT,
        related_name="review_count_audits",
    )
    previous_count = models.PositiveIntegerField()
    corrected_count = models.PositiveIntegerField()
    reason = models.TextField()
    documentation = models.TextField()
    administrator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="review_count_adjustments",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "review_count_audits"
        ordering = ["-created_at"]
