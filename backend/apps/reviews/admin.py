from django.contrib import admin, messages
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.urls import path, reverse
from django.db import transaction

from apps.users.models import User
from .models import Review, ReviewCountAudit, ReviewModerationEvent, ReviewReport
from .services import moderate_review


class ReviewModerationEventInline(admin.TabularInline):
    model = ReviewModerationEvent
    extra = 0
    can_delete = False
    fields = ("action", "reason", "administrator", "created_at")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return _is_super_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return False

class ReviewReportInline(admin.TabularInline):
    model = ReviewReport
    extra = 0
    can_delete = False
    fields = ("reporter", "reason", "created_at", "resolved_by", "resolved_at")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return _is_super_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return False


def _is_super_admin(user):
    return bool(
        user.is_superuser
        or getattr(user, "role", None) == User.ROLE_SUPER_ADMIN
    )


@admin.register(ReviewReport)
class ReviewReportAdmin(admin.ModelAdmin):
    list_display = ("review", "review_school", "reporter", "created_at", "resolved_at")
    list_filter = ("resolved_at", "created_at")
    search_fields = ("review__school__school_name", "review__title", "reason")
    list_select_related = ("review", "review__school", "reporter", "resolved_by")
    readonly_fields = (
        "review",
        "reporter",
        "reason",
        "created_at",
        "resolved_at",
        "resolved_by",
    )
    actions = ("resolve_reports",)

    @admin.display(description="School")
    def review_school(self, obj):
        return obj.review.school.school_name

    def has_module_permission(self, request):
        return _is_super_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return _is_super_admin(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return _is_super_admin(request.user)

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Mark selected reports resolved")
    def resolve_reports(self, request, queryset):
        if not _is_super_admin(request.user):
            raise PermissionDenied
        queryset.filter(resolved_at__isnull=True).update(
            resolved_at=timezone.now(),
            resolved_by=request.user,
        )


@admin.register(ReviewModerationEvent)
class ReviewModerationEventAdmin(admin.ModelAdmin):
    list_display = ("review", "action", "administrator", "created_at")
    list_filter = ("action", "created_at")
    search_fields = ("review__school__school_name", "review__title", "reason")
    list_select_related = ("review", "review__school", "administrator")
    readonly_fields = tuple(
        field.name for field in ReviewModerationEvent._meta.fields
    )

    def has_module_permission(self, request):
        return _is_super_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return _is_super_admin(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ReviewCountAudit)
class ReviewCountAuditAdmin(admin.ModelAdmin):
    list_display = (
        "school",
        "previous_count",
        "corrected_count",
        "administrator",
        "created_at",
    )
    list_filter = ("created_at",)
    search_fields = ("school__school_name", "reason", "documentation")
    readonly_fields = tuple(field.name for field in ReviewCountAudit._meta.fields)

    def has_module_permission(self, request):
        return _is_super_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return _is_super_admin(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


def _assigned_school_id(user):
    if getattr(user, "role", None) != User.ROLE_SCHOOL_ADMIN:
        return None
    try:
        return user.school_admin_profile.school_id
    except ObjectDoesNotExist:
        return None


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    change_form_template = "admin/reviews/review/change_form.html"
    list_display = (
        "school",
        "rating",
        "author_name",
        "status",
        "is_verified",
        "report_count",
        "moderated_by",
        "moderated_at",
        "created_at",
    )
    list_filter = ("status", "is_verified", "rating")
    search_fields = (
        "title",
        "body",
        "author_name",
        "school__school_name",
        "user__username",
        "user__email",
    )
    autocomplete_fields = ("school", "user")
    date_hierarchy = "created_at"
    readonly_fields = (
        "review_id",
        "school",
        "user",
        "author_name",
        "rating",
        "academics_rating",
        "facilities_rating",
        "safety_rating",
        "communication_rating",
        "title",
        "body",
        "status",
        "is_verified",
        "moderated_by",
        "moderated_at",
        "created_at",
        "updated_at",
    )
    actions = ("approve_reviews", "reject_reviews")
    inlines = (ReviewModerationEventInline, ReviewReportInline)

    def get_urls(self):
        opts = self.model._meta
        custom_urls = [
            path(
                "<path:object_id>/approve/",
                self.admin_site.admin_view(self.approve_view),
                name=f"{opts.app_label}_{opts.model_name}_approve",
            ),
            path(
                "<path:object_id>/reject/",
                self.admin_site.admin_view(self.reject_view),
                name=f"{opts.app_label}_{opts.model_name}_reject",
            ),
            path(
                "<path:object_id>/remove/",
                self.admin_site.admin_view(self.remove_view),
                name=f"{opts.app_label}_{opts.model_name}_remove",
            ),
        ]
        return custom_urls + super().get_urls()

    def can_moderate(self, user):
        role = getattr(user, "role", None)
        return role == User.ROLE_SUPER_ADMIN or (
            role != User.ROLE_SCHOOL_ADMIN
            and getattr(user, "is_superuser", False)
        )

    def render_change_form(self, request, context, *args, **kwargs):
        context["can_moderate_reviews"] = self.can_moderate(request.user)
        return super().render_change_form(request, context, *args, **kwargs)

    @admin.display(description="Reports")
    def report_count(self, obj):
        return obj.reports.count()

    def _moderate_queryset(self, queryset, user, decision):
        action = (
            ReviewModerationEvent.ACTION_APPROVED
            if decision == Review.STATUS_APPROVED
            else ReviewModerationEvent.ACTION_REJECTED
        )
        updated = 0
        with transaction.atomic():
            for review in queryset.only("pk").iterator():
                updated += bool(moderate_review(review.pk, user, action))
        return updated

    def _moderate_view(self, request, object_id, decision):
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        if not self.can_moderate(request.user):
            raise PermissionDenied
        review = get_object_or_404(self.get_queryset(request), pk=object_id)
        updated = self._moderate_queryset(
            self.get_queryset(request).filter(pk=review.pk),
            request.user,
            decision,
        )
        if updated:
            self.message_user(
                request,
                "Review accepted." if decision == Review.STATUS_APPROVED else "Review rejected.",
                messages.SUCCESS,
            )
        else:
            self.message_user(
                request,
                "Only pending reviews can be moderated.",
                messages.WARNING,
            )
        return redirect(
            reverse(
                f"admin:{self.model._meta.app_label}_{self.model._meta.model_name}_change",
                args=[review.pk],
            )
        )

    def approve_view(self, request, object_id):
        return self._moderate_view(request, object_id, Review.STATUS_APPROVED)

    def reject_view(self, request, object_id):
        return self._moderate_view(request, object_id, Review.STATUS_REJECTED)

    def remove_view(self, request, object_id):
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        if not self.can_moderate(request.user):
            raise PermissionDenied
        reason = request.POST.get("reason", "").strip()
        if not reason:
            self.message_user(
                request,
                "A removal reason is required.",
                messages.ERROR,
            )
            return redirect(
                reverse(
                    f"admin:{self.model._meta.app_label}_{self.model._meta.model_name}_change",
                    args=[object_id],
                )
            )
        review = get_object_or_404(self.get_queryset(request), pk=object_id)
        try:
            removed = moderate_review(
                review.pk,
                request.user,
                ReviewModerationEvent.ACTION_REMOVED,
                reason,
            )
        except ValueError as error:
            self.message_user(request, str(error), messages.ERROR)
        else:
            self.message_user(
                request,
                "Review removed from public display and the reason was recorded."
                if removed
                else "This review was already removed.",
                messages.SUCCESS if removed else messages.WARNING,
            )
        return redirect(
            reverse(
                f"admin:{self.model._meta.app_label}_{self.model._meta.model_name}_change",
                args=[review.pk],
            )
        )

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if request.user.role == User.ROLE_SCHOOL_ADMIN:
            school_id = _assigned_school_id(request.user)
            if school_id is None:
                return queryset.none()
            return queryset.filter(school_id=school_id)
        return queryset

    def has_module_permission(self, request):
        role = getattr(request.user, "role", None)
        if role == User.ROLE_SCHOOL_ADMIN:
            return _assigned_school_id(request.user) is not None
        return bool(
            getattr(request.user, "is_superuser", False)
            or role in (User.ROLE_SUPER_ADMIN, User.ROLE_STAFF_ADMIN)
        )

    def has_view_permission(self, request, obj=None):
        role = getattr(request.user, "role", None)
        if role == User.ROLE_SCHOOL_ADMIN:
            school_id = _assigned_school_id(request.user)
            return school_id is not None and (obj is None or obj.school_id == school_id)
        return bool(
            getattr(request.user, "is_superuser", False)
            or role in (User.ROLE_SUPER_ADMIN, User.ROLE_STAFF_ADMIN)
        )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        role = getattr(request.user, "role", None)
        if role == User.ROLE_SCHOOL_ADMIN:
            return False
        return bool(
            getattr(request.user, "is_superuser", False)
            or role == User.ROLE_SUPER_ADMIN
        )

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        role = getattr(request.user, "role", None)
        if role == User.ROLE_SCHOOL_ADMIN:
            return {}
        actions = super().get_actions(request)
        if role != User.ROLE_SUPER_ADMIN and not getattr(
            request.user, "is_superuser", False
        ):
            actions.pop("approve_reviews", None)
            actions.pop("reject_reviews", None)
        return actions

    @admin.action(description="Approve selected pending reviews")
    def approve_reviews(self, request, queryset):
        if not self.can_moderate(request.user):
            raise PermissionDenied
        updated = self._moderate_queryset(queryset, request.user, Review.STATUS_APPROVED)
        self.message_user(request, f"{updated} review(s) approved.")

    @admin.action(description="Reject selected reviews")
    def reject_reviews(self, request, queryset):
        if not self.can_moderate(request.user):
            raise PermissionDenied
        updated = self._moderate_queryset(queryset, request.user, Review.STATUS_REJECTED)
        self.message_user(request, f"{updated} review(s) rejected.")
