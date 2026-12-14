import csv
import logging
from io import StringIO

from botocore.exceptions import BotoCoreError, ClientError
from rest_framework.exceptions import ValidationError as RestValidationError
from django import forms
from django.contrib import admin, messages
from django.core.exceptions import (
    ObjectDoesNotExist,
    PermissionDenied,
    SuspiciousFileOperation,
    ValidationError,
)
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Max, Q
from django.http import FileResponse, Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html, format_html_join
from rest_framework.exceptions import APIException

from apps.geography.models import City, State
from apps.notifications.otp import OtpError
from apps.users.models import User
from apps.users.school_admin_scope import (
    AssignedSchoolAdminMixin,
    CatalogVisibleToSchoolAdminMixin,
    assigned_school_id,
    manages_own_school,
)
from config.school_media import rewrite_school_media_url
from apps.contact_validation import normalize_phone_number
from .services import SchoolVerificationError, set_school_verification_status
from .engagement import annotate_school_count_metrics
from .models import (
    Board,
    SchoolType,
    Grade,
    Facility,
    School,
    SchoolPhoto,
    SchoolVideo,
    SchoolFacility,
    SchoolGrade,
    SchoolFAQ,
    PromotionPackage,
    FeaturedPromotion,
    SchoolVerificationEvent,
    SchoolProfileChange,
    SchoolContentChange,
    SchoolEngagement,
    SchoolEngagementWeight,
    SchoolPopularity,
    SchoolPopularityConfig,
    FeaturedPromotionHistory,
    SchoolViewCountBaseline,
    SchoolViewCountAudit,
    SchoolCountDisplayAudit,
    SchoolClaimAuditEvent,
    SchoolClaimDocument,
    SchoolClaimRequest,
    SchoolClaimVerification,
    SchoolOwnership,
    SchoolOwnershipAuditEvent,
)

from .utils import next_school_code


def _is_count_display_admin(user):
    return bool(
        user.is_superuser
        or getattr(user, "role", None) == User.ROLE_SUPER_ADMIN
    )


def _is_super_admin(user):
    return bool(
        user.is_authenticated
        and (user.is_superuser or getattr(user, "role", None) == User.ROLE_SUPER_ADMIN)
    )


class SchoolAdminForm(forms.ModelForm):
    count_change_reason = forms.CharField(
        required=False,
        label="Count/rating display change reason",
        widget=forms.Textarea(attrs={"rows": 2}),
    )
    count_change_documentation = forms.CharField(
        required=False,
        label="Supporting documentation",
        widget=forms.Textarea(attrs={"rows": 2}),
    )
    school_code = forms.CharField(
        required=False,
        label="School code",
        help_text="Generated automatically when the school is added.",
    )

    class Meta:
        model = School
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "slug" in self.fields:
            self.fields["slug"].help_text = (
                "Profile URL segment ({slug} in the school detail template). "
                "Changing it creates a redirect from the old public URL."
            )

    def clean(self):
        cleaned_data = super().clean()
        count_fields = (
            "admin_managed_review_count_enabled",
            "admin_display_review_count",
            "admin_managed_view_count_enabled",
            "admin_display_view_count",
            "admin_managed_rating_enabled",
            "admin_display_rating",
        )
        if any(field in self.changed_data for field in count_fields):
            if not (cleaned_data.get("count_change_reason") or "").strip():
                self.add_error("count_change_reason", "A reason is required for count display changes.")
            if not (cleaned_data.get("count_change_documentation") or "").strip():
                self.add_error(
                    "count_change_documentation",
                    "Supporting documentation is required for count display changes.",
                )
        return cleaned_data

    def clean_admin_display_rating(self):
        value = self.cleaned_data.get("admin_display_rating")
        if value is not None and not 0 <= value <= 5:
            raise forms.ValidationError("Display rating must be between 0 and 5.")
        return value

    def clean_school_code(self):
        return (self.cleaned_data.get("school_code") or "").strip()

    def clean_phone(self):
        value = (self.cleaned_data.get("phone") or "").strip()
        if not value:
            return ""
        try:
            normalized = normalize_phone_number(value)
        except RestValidationError as error:
            raise forms.ValidationError(error.detail)
        from apps.contact_validation import PHONE_COUNTRY_DIAL_CODES
        dial_code = next(
            (
                code
                for code in sorted(PHONE_COUNTRY_DIAL_CODES, key=len, reverse=True)
                if normalized.startswith(code)
            ),
            "",
        )
        return "+" + dial_code + " " + normalized[len(dial_code):]

    def clean_slug(self):
        value = (self.cleaned_data.get("slug") or "").strip()
        if value:
            return value
        name = (self.cleaned_data.get("school_name") or "").strip()
        if not name:
            raise forms.ValidationError("Enter a school name to generate the URL slug.")
        from .utils import unique_school_slug
        return unique_school_slug(name)

    def save(self, commit=True):
        school = super().save(commit=False)
        if not school.school_code:
            school.school_code = next_school_code()
        if commit:
            school.save()
            self.save_m2m()
        return school
from .content_changes import (
    content_change_rows,
    review_school_content_change,
    submit_school_content_change,
)
from .change_verification import send_school_change_code
from .profile_changes import (
    PROFILE_CHANGE_FIELDS,
    profile_change_rows,
    review_school_profile_change,
    submit_school_profile_changes,
)
from .public_urls import public_school_url


logger = logging.getLogger(__name__)


def media_preview_html(url):
    """Show the R2 proxy URL Django actually serves, not www.boardingedu.com."""
    src = rewrite_school_media_url(url)
    if not src:
        return "No image URL"
    return format_html(
        '<img src="{}" alt="" style="max-width:180px;max-height:120px;object-fit:cover;'
        'border-radius:8px;display:block;margin:6px 0;" />'
        '<a href="{}" target="_blank" rel="noopener">{}</a>',
        src,
        src,
        src,
    )


def render_fee_structures_panel(obj):
    if obj is None or obj.pk is None:
        return "Save the school before adding its fee structures."

    add_url = f"{reverse('admin:fees_feestructure_add')}?school={obj.pk}"
    structures = (
        obj.fee_structures.select_related("academic_year")
        .annotate(item_count=Count("fee_items"))
        .order_by("-academic_year__start_date")
    )
    if not structures:
        return format_html(
            '<p>No fee structures yet. '
            '<a class="button" href="{}">Add fee structure</a></p>'
            '<p>Create the academic-year structure, add fee components, then publish it '
            'to display it on the school profile.</p>',
            add_url,
        )

    rows = format_html_join(
        "",
        '<li><a href="{}">{}</a> — {} · {} fee item{}</li>',
        (
            (
                reverse("admin:fees_feestructure_change", args=(structure.pk,)),
                f"{structure.academic_year.year_code}: {structure.structure_name}",
                "Published" if structure.status and structure.published else "Draft",
                structure.item_count,
                "" if structure.item_count == 1 else "s",
            )
            for structure in structures
        ),
    )
    return format_html(
        '<ul>{}</ul><p><a class="button" href="{}">Add fee structure</a></p>',
        rows,
        add_url,
    )


def is_verification_admin(user):
    """Staff admins, super admins, and Django superusers may verify schools.

    A superuser created with ``createsuperuser`` keeps the default Parent role
    until it is changed, but still owns the platform and must reach this queue.
    """
    if not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False):
        return True
    return getattr(user, "role", None) in (
        User.ROLE_STAFF_ADMIN,
        User.ROLE_SUPER_ADMIN,
    )


def is_school_change_reviewer(user):
    return bool(
        getattr(user, "is_authenticated", False)
        and (
            getattr(user, "is_superuser", False)
            or getattr(user, "role", None) == User.ROLE_SUPER_ADMIN
        )
    )


class SchoolVerificationAdminForm(forms.Form):
    school_id = forms.UUIDField(widget=forms.HiddenInput)
    status = forms.ChoiceField(choices=School.VERIFICATION_CHOICES)
    note = forms.CharField(
        max_length=1000,
        widget=forms.Textarea(attrs={"rows": 2}),
    )


# ============================================================
# MASTER DATA
# ============================================================

@admin.register(Board)
class BoardAdmin(CatalogVisibleToSchoolAdminMixin, admin.ModelAdmin):
    list_display = (
        "board_code",
        "board_name",
        "slug",
        "status",
        "created_at",
    )
    list_filter = ("status",)
    search_fields = ("board_code", "board_name", "slug")
    prepopulated_fields = {"slug": ("board_name",)}
    ordering = ("board_name",)


@admin.register(SchoolType)
class SchoolTypeAdmin(CatalogVisibleToSchoolAdminMixin, admin.ModelAdmin):
    list_display = (
        "type_code",
        "type_name",
        "slug",
        "status",
        "created_at",
    )
    list_filter = ("status",)
    search_fields = ("type_code", "type_name", "slug")
    ordering = ("type_name",)
    readonly_fields = (
        "type_code",
        "type_name",
        "slug",
        "status",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Grade)
class GradeAdmin(CatalogVisibleToSchoolAdminMixin, admin.ModelAdmin):
    list_display = (
        "grade_code",
        "grade_name",
        "sort_order",
        "status",
        "created_at",
    )
    list_filter = ("status",)
    search_fields = ("grade_code", "grade_name")
    ordering = ("sort_order",)


@admin.register(SchoolFAQ)
class SchoolFAQAdmin(admin.ModelAdmin):
    list_display = (
        "question",
        "category",
        "country",
        "state",
        "city",
        "location",
        "board",
        "school_type",
        "sort_order",
        "status",
    )
    list_filter = ("category", "status", "country", "state", "city", "location", "board", "school_type")
    search_fields = ("question", "answer")
    ordering = ("sort_order", "question")


@admin.register(Facility)
class FacilityAdmin(CatalogVisibleToSchoolAdminMixin, admin.ModelAdmin):
    list_display = (
        "facility_code",
        "facility_name",
        "category",
        "slug",
        "status",
        "created_at",
    )
    list_filter = ("category", "status")
    search_fields = (
        "facility_code",
        "facility_name",
        "slug",
        "category",
    )
    prepopulated_fields = {"slug": ("facility_name",)}
    ordering = ("category", "facility_name")


# ============================================================
# SCHOOL
# ============================================================

class SchoolContentApprovalInlineMixin:
    def has_add_permission(self, request, obj=None):
        return not manages_own_school(request.user) and super().has_add_permission(
            request, obj
        )

    def has_change_permission(self, request, obj=None):
        return not manages_own_school(request.user) and super().has_change_permission(
            request, obj
        )

    def has_delete_permission(self, request, obj=None):
        return not manages_own_school(request.user) and super().has_delete_permission(
            request, obj
        )


class SchoolFacilityInline(SchoolContentApprovalInlineMixin, admin.TabularInline):
    model = SchoolFacility
    extra = 1
    autocomplete_fields = ("facility",)
    fields = (
        "facility",
        "available",
        "quantity_or_capacity",
        "description",
    )
    verbose_name = "Facility"
    verbose_name_plural = "Facilities"

class SchoolGradeInline(SchoolContentApprovalInlineMixin, admin.TabularInline):
    model = SchoolGrade
    extra = 5
    autocomplete_fields = ("grade",)
    fields = (
        "grade",
        "seats_available",
        "entry_age_min",
        "entry_age_max",
        "is_active",
    )
    verbose_name = "Grade offered"
    verbose_name_plural = "Grades"

class SchoolPhotoInline(SchoolContentApprovalInlineMixin, admin.TabularInline):
    model = SchoolPhoto
    extra = 1
    verbose_name = "Photograph"
    verbose_name_plural = "Photographs"
    readonly_fields = ("photo_preview",)
    fields = (
        "photo_url",
        "photo_preview",
        "caption",
        "alt_text",
        "category",
        "sort_order",
        "status",
    )

    @admin.display(description="Preview")
    def photo_preview(self, obj):
        return media_preview_html(getattr(obj, "photo_url", ""))

class SchoolVideoInline(admin.TabularInline):
    model = SchoolVideo
    extra = 0
    verbose_name = "Video"
    verbose_name_plural = "Videos"
    fields = ("video_url", "thumbnail_url", "caption", "category", "sort_order", "status")


class ProfileGapFilter(admin.SimpleListFilter):
    title = "profile gaps"
    parameter_name = "profile_gap"

    def lookups(self, request, model_admin):
        return (
            ("logo", "Missing logo"),
            ("cover", "Missing cover photograph"),
            ("about", "Missing description"),
            ("contact", "Missing phone and email"),
            ("locality", "Missing locality"),
            ("board", "Missing education board"),
            ("fees", "Missing published fees"),
        )

    def queryset(self, request, queryset):
        blank = {
            "logo": Q(school_logo_url="") | Q(school_logo_url__isnull=True),
            "cover": Q(school_image_url="") | Q(school_image_url__isnull=True),
            "about": Q(about="") | Q(about__isnull=True),
            "contact": (Q(phone="") | Q(phone__isnull=True)) & (Q(email="") | Q(email__isnull=True)),
            "locality": Q(location__isnull=True),
        }
        if self.value() in blank:
            return queryset.filter(blank[self.value()])
        if self.value() == "board":
            return queryset.annotate(board_count=Count("boards", distinct=True)).filter(board_count=0)
        if self.value() == "fees":
            return queryset.exclude(fee_structures__published=True, fee_structures__status=True)
        return queryset


class SchoolAdminReadOnlyCountsForm(SchoolAdminForm):
    count_change_reason = None
    count_change_documentation = None


@admin.register(School)
class SchoolAdmin(AssignedSchoolAdminMixin, admin.ModelAdmin):
    form = SchoolAdminForm
    school_filter = "pk"
    school_admin_can_add = False
    school_admin_can_delete = False
    change_list_template = "admin/schools/school/change_list.html"
    change_form_template = "admin/schools/school/change_form.html"
    list_per_page = 8
    list_display = (
        "school_code",
        "school_name",
        "city",
        "location",
        "board_names",
        "school_type_names",
        "gender",
        "actual_review_count_admin",
        "display_review_count_admin",
        "actual_view_count_admin",
        "display_view_count_admin",
        "actual_rating_admin",
        "display_rating_admin",
        "admin_managed_rating_enabled",
        "admin_managed_review_count_enabled",
        "admin_managed_view_count_enabled",
        "verification_status",
        "is_featured",
        "status",
    )

    list_filter = (
        "status",
        "verification_status",
        "is_featured",
        "gender",
        "admin_managed_review_count_enabled",
        "admin_managed_view_count_enabled",
        "admin_managed_rating_enabled",
        "school_types",
        "boards",
        "country",
        "state",
        "city",
        ProfileGapFilter,
    )

    search_fields = (
        "school_code",
        "school_name",
        "short_name",
        "school_logo_url",
        "school_image_url",
        "slug",
        "address",
        "pincode",
        "phone",
        "email",
    )

    autocomplete_fields = (
        "country",
        "state",
        "city",
        "location",
    )
    filter_horizontal = ("boards", "school_types")

    prepopulated_fields = {
        "slug": ("school_name",),
    }

    @admin.display(description="Fee structures")
    def fee_structures_panel(self, obj):
        return render_fee_structures_panel(obj)

    @admin.display(description="Fee management")
    def school_admin_fee_workspace_link(self, obj):
        from config.admin_dashboard import _school_workspace_section_url

        return format_html(
            '<a class="button" href="{}">Manage fees in the school workspace</a>',
            _school_workspace_section_url("fees", obj),
        )

    @admin.display(description="Logo preview")
    def school_logo_preview(self, obj):
        return media_preview_html(getattr(obj, "school_logo_url", ""))

    @admin.display(description="Cover preview")
    def school_image_preview(self, obj):
        return media_preview_html(getattr(obj, "school_image_url", ""))

    readonly_fields = (
        "created_at",
        "updated_at",
        "verification_status",
        "fee_structures_panel",
        "school_logo_preview",
        "school_image_preview",
        "profile_review_status",
        "actual_review_count_admin",
        "actual_view_count_admin",
        "actual_rating_admin",
        "display_rating_admin",
        "count_display_updated_by",
        "count_display_updated_at",
    )

    fieldsets = (
        (
            "Logo and cover",
            {
                "fields": (
                    "school_logo_url",
                    "school_logo_preview",
                    "school_image_url",
                    "school_image_preview",
                ),
                "description": "Paste the image address already stored for this school. Saving does not upload a new file.",
            },
        ),
        (
            "Basic information",
            {
                "fields": (
                    "school_name",
                    "short_name",
                    "school_code",
                    "slug",
                    "primary_url_category",
                    "established_year",
                )
            },
        ),
        (
            "Location",
            {
                "fields": (
                    "country",
                    "state",
                    "city",
                    "location",
                    "address",
                    "pincode",
                    "lat",
                    "lng",
                )
            },
        ),
        (
            "Academics",
            {
                "fields": (
                    "boards",
                    "school_types",
                    "gender",
                )
            },
        ),
        (
            "Contact",
            {
                "fields": (
                    "phone",
                    "email",
                    "website",
                    "principal_name",
                )
            },
        ),
        (
            "Profile",
            {
                "fields": (
                    "tagline",
                    "about",
                    "overview_read_more_limit",
                    "overview_read_more_title",
                    "student_teacher_ratio",
                    "admission_open",
                    "profile_review_status",
                ),
                "description": (
                    "Keep the public profile factual and current. Core school details "
                    "and related facilities, grades, fees, documents, and photographs "
                    "remain unchanged publicly until a Super Admin approves them."
                ),
            },
        ),
        (
            "Popularity & Engagement Management",
            {
                "fields": (
                    "actual_review_count_admin",
                    "admin_display_review_count",
                    "admin_managed_review_count_enabled",
                    "actual_view_count_admin",
                    "admin_display_view_count",
                    "admin_managed_view_count_enabled",
                    "actual_rating_admin",
                    "admin_display_rating",
                    "admin_managed_rating_enabled",
                    "display_rating_admin",
                    "count_display_updated_by",
                    "count_display_updated_at",
                    "count_change_reason",
                    "count_change_documentation",
                ),
                "description": (
                    "Actual counts remain based on approved reviews and recorded views. "
                    "When an admin-managed count is enabled, the public site labels it "
                    "as an admin-managed display figure, not verified activity. "
                    "Actual ratings remain averages of approved parent reviews; any "
                    "admin-managed display rating is explicitly labeled where shown."
                ),
            },
        ),
        (
            "SEO",
            {
                "fields": (
                    "seo_title",
                    "seo_description",
                ),
                "description": (
                    "Optional search title and description. The title allows up to 300 characters "
                    "and the description allows up to 10,000 characters."
                ),
            },
        ),
        (
            "Publishing",
            {
                "fields": (
                    "boarding_required",
                    "is_featured",
                    "status",
                    "verification_status",
                    "published_at",
                )
            },
        ),
        (
            "Fees",
            {
                "fields": ("fee_structures_panel",),
                "description": (
                    "Manage academic-year fee schedules and their fee items here. "
                    "Only active, published schedules appear on the public school profile."
                ),
            },
        ),
        (
            "System Information",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )

    inlines = [
        SchoolPhotoInline,
        SchoolVideoInline,
        SchoolFacilityInline,
        SchoolGradeInline,
    ]

    list_select_related = (
        "country",
        "state",
        "city",
        "location",
    )

    def get_queryset(self, request):
        return annotate_school_count_metrics(
            super().get_queryset(request).prefetch_related("school_types")
        )

    def get_urls(self):
        custom_urls = [
            path(
                "profile-review/",
                self.admin_site.admin_view(self.profile_review_queue_view),
                name="schools_school_profile_review_queue",
            ),
            path(
                "verification-queue/",
                self.admin_site.admin_view(self.verification_queue_view),
                name="schools_school_verification_queue",
            ),
        ]
        return custom_urls + super().get_urls()

    def profile_review_queue_view(self, request):
        if not is_school_change_reviewer(request.user):
            return HttpResponseForbidden(
                "School content review access requires Super Admin."
            )

        if request.method == "POST":
            action = request.POST.get("action")
            change_id = request.POST.get("change_id")
            content_change_id = request.POST.get("content_change_id")
            note = request.POST.get("review_note", "").strip()
            if action == "send_code":
                try:
                    selected_change_id = forms.UUIDField().clean(change_id)
                    send_school_change_code(
                        request.POST.get("change_type", ""),
                        selected_change_id,
                    )
                except ValidationError:
                    messages.error(request, "Choose a valid school submission.")
                except ValueError as error:
                    messages.error(request, str(error))
                except OtpError as error:
                    if error.code == "cooldown":
                        message = "Wait before requesting another verification code."
                    elif error.code == "rate_limited":
                        message = "Too many verification codes were requested. Try again later."
                    elif error.code == "otp_store_unavailable":
                        message = "Verification is temporarily unavailable. Try again later."
                    elif error.code == "email_missing":
                        message = "The school admin does not have an email address on the account."
                    else:
                        message = (
                            "The verification code could not be sent. "
                            f"Delivery error: {error.code}."
                        )
                    messages.error(request, message)
                else:
                    messages.success(
                        request,
                        "A verification code was sent to the school admin's registered email.",
                    )
                return redirect("admin:schools_school_profile_review_queue")

            if action not in {"approve", "reject"}:
                messages.error(request, "Choose whether to approve or reject this submission.")
            elif action == "reject" and not note:
                messages.error(request, "Add a reason before rejecting a submission.")
            else:
                try:
                    selected_change_id = forms.UUIDField().clean(
                        content_change_id or change_id
                    )
                except ValidationError:
                    messages.error(request, "Choose a valid school submission.")
                else:
                    if content_change_id:
                        try:
                            change = review_school_content_change(
                                change_id=selected_change_id,
                                reviewer=request.user,
                                approve=action == "approve",
                                note=note,
                            )
                        except SchoolContentChange.DoesNotExist:
                            messages.error(request, "That content submission no longer exists.")
                        except (ValueError, ValidationError) as error:
                            messages.error(request, str(error))
                        except ObjectDoesNotExist:
                            messages.error(
                                request,
                                "A referenced record no longer exists. No public changes were applied.",
                            )
                        except IntegrityError:
                            messages.error(
                                request,
                                "This submission conflicts with current school data. No public changes were applied.",
                            )
                        else:
                            messages.success(
                                request,
                                f"{change.school.school_name} {change.get_content_type_display().lower()} submission {change.get_status_display().lower()}.",
                            )
                            return redirect("admin:schools_school_profile_review_queue")
                    else:
                        try:
                            change = review_school_profile_change(
                                change_id=selected_change_id,
                                reviewer=request.user,
                                approve=action == "approve",
                                note=note,
                            )
                        except SchoolProfileChange.DoesNotExist:
                            messages.error(request, "That profile submission no longer exists.")
                        except ValueError as error:
                            messages.error(request, str(error))
                        else:
                            messages.success(
                                request,
                                f"{change.school.school_name} profile submission {change.get_status_display().lower()}.",
                            )
                            return redirect("admin:schools_school_profile_review_queue")

        pending_changes = (
            SchoolProfileChange.objects.filter(status=SchoolProfileChange.STATUS_PENDING)
            .select_related("school", "submitted_by", "school__country", "school__state", "school__city")
            .order_by("submitted_at")
        )
        rows = [
            {
                "change": change,
                "fields": profile_change_rows(change),
                "school_url": reverse("admin:schools_school_change", args=[change.school_id]),
            }
            for change in pending_changes
        ]
        pending_content_changes = (
            SchoolContentChange.objects.filter(
                status=SchoolContentChange.STATUS_PENDING
            )
            .select_related("school", "submitted_by")
            .order_by("submitted_at")
        )
        content_rows = [
            {
                "change": change,
                "fields": content_change_rows(change),
                "school_url": reverse(
                    "admin:schools_school_change", args=[change.school_id]
                ),
            }
            for change in pending_content_changes
        ]
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Pending school changes",
            "pending_changes": rows,
            "pending_content_changes": content_rows,
        }
        return render(
            request,
            "admin/schools/school/profile_change_queue.html",
            context,
        )

    def verification_queue_view(self, request):
        if not is_verification_admin(request.user):
            return HttpResponseForbidden(
                "Verification access requires Staff Admin or Super Admin."
            )

        error_form = None
        if request.method == "POST":
            form = SchoolVerificationAdminForm(request.POST)
            if form.is_valid():
                try:
                    school, _ = set_school_verification_status(
                        school_id=form.cleaned_data["school_id"],
                        actor=request.user,
                        new_status=form.cleaned_data["status"],
                        note=form.cleaned_data["note"],
                    )
                except School.DoesNotExist:
                    form.add_error("school_id", "The selected school no longer exists.")
                except SchoolVerificationError as error:
                    form.add_error(error.field, str(error))
                else:
                    messages.success(
                        request,
                        f"{school.school_name} verification status was updated.",
                    )
                    return redirect("admin:schools_school_verification_queue")
            error_form = form

        pending_schools = School.objects.filter(
            verification_status="PENDING",
        ).select_related("city", "state").order_by("school_name")
        paginator = Paginator(pending_schools, 50)
        page_obj = paginator.get_page(request.GET.get("p"))
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Pending school verification",
            "schools": page_obj.object_list,
            "page_obj": page_obj,
            "verification_statuses": School.VERIFICATION_CHOICES,
            "error_form": error_form,
        }
        return render(
            request,
            "admin/schools/school/verification_queue.html",
            context,
        )

    @admin.display(description="Boards")
    def board_names(self, obj):
        return ", ".join(obj.boards.values_list("board_name", flat=True))

    @admin.display(description="School types")
    def school_type_names(self, obj):
        return ", ".join(obj.school_types.values_list("type_name", flat=True))

    @admin.display(description="Actual reviews", ordering="actual_review_count")
    def actual_review_count_admin(self, obj):
        return getattr(obj, "actual_review_count", 0)

    @admin.display(description="Display reviews", ordering="display_review_count")
    def display_review_count_admin(self, obj):
        return getattr(obj, "display_review_count", 0)

    @admin.display(description="Actual views", ordering="actual_view_count")
    def actual_view_count_admin(self, obj):
        return getattr(obj, "actual_view_count", 0)

    @admin.display(description="Display views", ordering="display_view_count")
    def display_view_count_admin(self, obj):
        return getattr(obj, "display_view_count", 0)

    @admin.display(description="Actual rating", ordering="actual_average_rating")
    def actual_rating_admin(self, obj):
        value = getattr(obj, "actual_average_rating", None)
        return round(float(value), 1) if value is not None else "—"

    @admin.display(description="Display rating")
    def display_rating_admin(self, obj):
        if obj.admin_managed_rating_enabled:
            return obj.admin_display_rating
        return self.actual_rating_admin(obj)

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        display_fields = (
            "admin_managed_review_count_enabled",
            "admin_display_review_count",
            "admin_managed_view_count_enabled",
            "admin_display_view_count",
            "admin_managed_rating_enabled",
            "admin_display_rating",
        )
        if not _is_count_display_admin(request.user):
            fields.extend(name for name in display_fields if name not in fields)
        if obj is not None:
            for name in ("school_code",):
                if name not in fields:
                    fields.append(name)
        if manages_own_school(request.user):
            for name in (
                "school_code",
                "slug",
                "primary_url_category",
                "status",
                "is_featured",
                "verification_status",
                "published_at",
                "boarding_required",
                "school_admin_fee_workspace_link",
            ):
                if name not in fields:
                    fields.append(name)
        return fields

    def get_form(self, request, obj=None, **kwargs):
        if not _is_count_display_admin(request.user):
            kwargs["form"] = SchoolAdminReadOnlyCountsForm
        return super().get_form(request, obj, **kwargs)

    def get_prepopulated_fields(self, request, obj=None):
        if obj is not None or manages_own_school(request.user):
            return {}
        return super().get_prepopulated_fields(request, obj)

    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        filtered_fieldsets = []
        for title, options in fieldsets:
            options = dict(options)
            if title == "Popularity & Engagement Management" and not _is_count_display_admin(request.user):
                options["fields"] = tuple(
                    field
                    for field in options["fields"]
                    if field not in ("count_change_reason", "count_change_documentation")
                )
            if manages_own_school(request.user) and title == "Fees":
                options["fields"] = ("school_admin_fee_workspace_link",)
            filtered_fieldsets.append((title, options))
        return filtered_fieldsets

    @admin.display(description="Profile review")
    def profile_review_status(self, obj):
        if obj is None or obj.pk is None:
            return "Save the profile before submitting changes for review."
        latest = obj.profile_changes.order_by("-submitted_at", "-pk").first()
        if latest is None:
            return "No profile edits are awaiting review."
        if latest.status == SchoolProfileChange.STATUS_PENDING:
            return (
                f"Submitted {latest.submitted_at:%b %d, %Y at %H:%M}. "
                "The currently approved profile remains public until these edits are approved."
            )
        if latest.status == SchoolProfileChange.STATUS_REJECTED:
            return (
                f"Your last profile submission was rejected on {latest.reviewed_at:%b %d, %Y}. "
                f"Review note: {latest.review_note or 'No reason was recorded.'}"
            )
        reviewed = (
            f" on {latest.reviewed_at:%b %d, %Y}"
            if latest.reviewed_at
            else ""
        )
        return f"Your last profile submission was {latest.get_status_display().lower()}{reviewed}."

    view_on_site = True

    def has_view_on_site_permission(self, request, obj=None):
        return bool(
            obj
            and obj.status
            and obj.verification_status == "VERIFIED"
        )

    def get_view_on_site_url(self, obj):
        if obj is None or obj._state.adding:
            return None
        return public_school_url(obj)

    def save_model(self, request, obj, form, change):
        if manages_own_school(request.user):
            values = {
                field_name: form.cleaned_data[field_name]
                for field_name in form.changed_data
                if field_name in PROFILE_CHANGE_FIELDS
            }
            pending = submit_school_profile_changes(obj, request.user, values)
            if pending:
                messages.success(
                    request,
                    "Your profile edits were submitted for Super Admin approval. The approved public profile remains live.",
                )
            elif values:
                messages.info(request, "There are no profile changes awaiting review.")
            return
        with transaction.atomic():
            display_fields = (
                "admin_managed_review_count_enabled",
                "admin_display_review_count",
                "admin_managed_view_count_enabled",
                "admin_display_view_count",
                "admin_managed_rating_enabled",
                "admin_display_rating",
            )
            previous = (
                School.objects.filter(pk=obj.pk).values(*display_fields).first()
                if change
                else {
                    "admin_managed_review_count_enabled": False,
                    "admin_display_review_count": 0,
                    "admin_managed_view_count_enabled": False,
                    "admin_display_view_count": 0,
                    "admin_managed_rating_enabled": False,
                    "admin_display_rating": 0,
                }
            )
            super().save_model(request, obj, form, change)
            current = {name: getattr(obj, name) for name in display_fields}
            if (
                _is_count_display_admin(request.user)
                and previous is not None
                and any(previous[name] != current[name] for name in display_fields)
            ):
                obj.count_display_updated_by = request.user
                obj.count_display_updated_at = timezone.now()
                obj.save(
                    update_fields=[
                        "count_display_updated_by",
                        "count_display_updated_at",
                        "updated_at",
                    ]
                )
                SchoolCountDisplayAudit.objects.create(
                    school=obj,
                    previous_review_count_enabled=previous["admin_managed_review_count_enabled"],
                    previous_review_count=previous["admin_display_review_count"],
                    new_review_count_enabled=current["admin_managed_review_count_enabled"],
                    new_review_count=current["admin_display_review_count"],
                    previous_view_count_enabled=previous["admin_managed_view_count_enabled"],
                    previous_view_count=previous["admin_display_view_count"],
                    new_view_count_enabled=current["admin_managed_view_count_enabled"],
                    new_view_count=current["admin_display_view_count"],
                    previous_rating_enabled=previous["admin_managed_rating_enabled"],
                    previous_rating=previous["admin_display_rating"],
                    new_rating_enabled=current["admin_managed_rating_enabled"],
                    new_rating=current["admin_display_rating"],
                    reason=form.cleaned_data["count_change_reason"].strip(),
                    documentation=form.cleaned_data["count_change_documentation"].strip(),
                    administrator=request.user,
                )

    def save_related(self, request, form, formsets, change):
        if manages_own_school(request.user):
            for formset in formsets:
                if formset.model is SchoolVideo:
                    self.save_formset(request, form, formset, change)
            return
        super().save_related(request, form, formsets, change)

    def save_formset(self, request, form, formset, change):
        if manages_own_school(request.user):
            if formset.model is not SchoolVideo:
                return
            videos = formset.save(commit=False)
            for video in formset.deleted_objects:
                submit_school_content_change(
                    form.instance,
                    request.user,
                    SchoolContentChange.TYPE_VIDEO,
                    f"VIDEO:{video.video_id}",
                    {},
                    action=SchoolContentChange.ACTION_DELETE,
                    target_id=video.video_id,
                )
            for video in videos:
                video.school = form.instance
                submit_school_content_change(
                    form.instance,
                    request.user,
                    SchoolContentChange.TYPE_VIDEO,
                    f"VIDEO:{video.video_id}",
                    {
                        "video_url": video.video_url,
                        "thumbnail_url": video.thumbnail_url,
                        "caption": video.caption,
                        "category": video.category,
                        "sort_order": video.sort_order,
                        "status": video.status,
                    },
                    target_id=video.video_id,
                )
            return
        super().save_formset(request, form, formset, change)


@admin.register(SchoolVerificationEvent)
class SchoolVerificationEventAdmin(admin.ModelAdmin):
    list_display = (
        "school",
        "previous_status",
        "new_status",
        "actor",
        "created_at",
    )
    list_filter = ("previous_status", "new_status", "created_at")
    search_fields = ("school__school_name", "school__school_code", "actor__username", "note")
    readonly_fields = (
        "event_id",
        "school",
        "previous_status",
        "new_status",
        "note",
        "actor",
        "created_at",
    )

    def has_module_permission(self, request):
        return is_verification_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return is_verification_admin(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SchoolFacility)
class SchoolFacilityAdmin(AssignedSchoolAdminMixin, admin.ModelAdmin):
    school_admin_can_add = False
    school_admin_can_change = False
    school_admin_can_delete = False

    list_display = (
        "school",
        "facility",
        "available",
        "quantity_or_capacity",
        "created_at",
    )

    list_filter = (
        "available",
    )

    search_fields = (
        "school__school_name",
        "school__school_code",
        "facility__facility_name",
        "facility__facility_code",
    )

    autocomplete_fields = (
        "school",
        "facility",
    )

    def changelist_view(self, request, extra_context=None):
        from config.admin_dashboard import _school_workspace_section_url

        school_id = assigned_school_id(request.user)
        if school_id is not None:
            return redirect(_school_workspace_section_url(
                "facilities",
                School.objects.filter(pk=school_id).first(),
                campus="ACADEMIC",
            ))
        return redirect(_school_workspace_section_url("facilities"))


@admin.register(SchoolGrade)
class SchoolGradeAdmin(AssignedSchoolAdminMixin, admin.ModelAdmin):
    school_admin_can_add = False
    school_admin_can_change = False
    school_admin_can_delete = False

    list_display = (
        "school",
        "grade",
        "seats_available",
        "entry_age_min",
        "entry_age_max",
        "is_active",
    )

    list_filter = (
        "is_active",
        "grade",
    )

    search_fields = (
        "school__school_name",
        "school__school_code",
        "grade__grade_name",
        "grade__grade_code",
    )

    autocomplete_fields = (
        "school",
        "grade",
    )

    list_select_related = ("school", "grade")

    def changelist_view(self, request, extra_context=None):
        from config.admin_dashboard import _school_workspace_section_url

        school_id = assigned_school_id(request.user)
        if school_id is not None:
            return redirect(_school_workspace_section_url(
                "grades",
                School.objects.filter(pk=school_id).first(),
                grade_group="EARLY",
            ))
        return redirect(_school_workspace_section_url("grades"))


@admin.register(SchoolEngagement)
class SchoolEngagementAdmin(admin.ModelAdmin):
    list_display = ("school", "event_type", "occurred_at", "suspicious")
    list_filter = ("event_type", "suspicious", "occurred_at")
    date_hierarchy = "occurred_at"
    search_fields = ("school__school_name", "school__school_code")
    list_select_related = ("school",)
    fields = (
        "event_id",
        "school",
        "event_type",
        "dedupe_bucket",
        "occurred_at",
        "suspicious",
    )
    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SchoolPopularity)
class SchoolPopularityAdmin(admin.ModelAdmin):
    list_display = (
        "school",
        "popularity_score",
        "unique_school_views",
        "unique_listing_clicks",
        "unique_comparisons",
        "unique_shortlists",
        "unique_enquiries",
        "calculated_at",
    )
    list_filter = ("calculated_at", "window_start")
    date_hierarchy = "calculated_at"
    search_fields = ("school__school_name", "school__school_code")
    list_select_related = ("school",)
    actions = ("recalculate_rankings",)
    readonly_fields = tuple(field.name for field in SchoolPopularity._meta.fields)

    @admin.action(description="Recalculate popularity rankings")
    def recalculate_rankings(self, request, queryset):
        from .tasks import refresh_school_popularity

        refresh_school_popularity.delay()
        self.message_user(
            request,
            "Popularity rankings have been queued for recalculation.",
            messages.SUCCESS,
        )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SchoolEngagementWeight)
class SchoolEngagementWeightAdmin(admin.ModelAdmin):
    list_display = ("event_type", "weight", "enabled")
    list_editable = ("weight", "enabled")
    ordering = ("event_type",)


@admin.register(SchoolPopularityConfig)
class SchoolPopularityConfigAdmin(admin.ModelAdmin):
    list_display = (
        "rolling_window_days",
        "half_life_days",
        "quality_weight",
        "review_saturation_count",
    )
    fields = (
        "rolling_window_days",
        "half_life_days",
        "quality_weight",
        "review_saturation_count",
    )

    def has_add_permission(self, request):
        return not SchoolPopularityConfig.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


class SchoolViewCountBaselineForm(forms.ModelForm):
    correction_reason = forms.CharField(
        required=True,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Explain the migration or technical issue being corrected.",
    )

    class Meta:
        model = SchoolViewCountBaseline
        fields = ("school", "baseline_count", "documentation")

    def clean_documentation(self):
        documentation = self.cleaned_data["documentation"].strip()
        if not documentation:
            raise forms.ValidationError("Supporting documentation is required.")
        return documentation


class BulkSchoolViewCountBaselineForm(forms.Form):
    source_rows = forms.CharField(
        label="School codes and baseline counts",
        widget=forms.Textarea(attrs={"rows": 12, "spellcheck": "false"}),
        help_text="Enter one school per line as SCHOOL_CODE,BASELINE_COUNT. A header row is optional.",
    )
    correction_reason = forms.CharField(
        required=True,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    documentation = forms.CharField(
        required=True,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def clean_source_rows(self):
        source_rows = self.cleaned_data["source_rows"]
        rows = []
        seen_codes = set()
        errors = []
        for line_number, columns in enumerate(csv.reader(StringIO(source_rows)), start=1):
            if not columns or all(not column.strip() for column in columns):
                continue
            if not rows and [column.strip().lower() for column in columns] == [
                "school_code",
                "baseline_count",
            ]:
                continue
            if len(columns) != 2:
                errors.append(f"Line {line_number}: expected SCHOOL_CODE,BASELINE_COUNT.")
                continue

            school_code = columns[0].strip()
            if not school_code:
                errors.append(f"Line {line_number}: school code is required.")
                continue
            code_key = school_code.casefold()
            if code_key in seen_codes:
                errors.append(f"Line {line_number}: duplicate school code {school_code}.")
                continue
            seen_codes.add(code_key)

            try:
                baseline_count = int(columns[1].strip())
            except ValueError:
                errors.append(f"Line {line_number}: baseline count must be a whole number.")
                continue
            if baseline_count < 0 or baseline_count > 9_223_372_036_854_775_807:
                errors.append(f"Line {line_number}: baseline count is outside the supported range.")
                continue
            rows.append((school_code, baseline_count))

        if not rows and not errors:
            errors.append("Enter at least one school and baseline count.")
        if errors:
            raise forms.ValidationError(errors)

        schools_by_code = {
            school.school_code.casefold(): school
            for school in School.objects.filter(
                school_code__in=[school_code for school_code, _ in rows],
            )
        }
        missing_codes = [
            school_code
            for school_code, _ in rows
            if school_code.casefold() not in schools_by_code
        ]
        if missing_codes:
            raise forms.ValidationError(
                "Unknown school code(s): " + ", ".join(missing_codes),
            )
        return [
            (schools_by_code[school_code.casefold()], baseline_count)
            for school_code, baseline_count in rows
        ]

    def clean_correction_reason(self):
        reason = self.cleaned_data["correction_reason"].strip()
        if not reason:
            raise forms.ValidationError("A correction reason is required.")
        return reason

    def clean_documentation(self):
        documentation = self.cleaned_data["documentation"].strip()
        if not documentation:
            raise forms.ValidationError("Supporting documentation is required.")
        return documentation


class SchoolViewCountFilterForm(forms.Form):
    school_type = forms.ModelChoiceField(
        queryset=SchoolType.objects.order_by("type_name"),
        required=False,
        label="Category / school type",
    )
    board = forms.ModelChoiceField(
        queryset=Board.objects.order_by("board_name"),
        required=False,
    )
    state = forms.ModelChoiceField(
        queryset=State.objects.order_by("state_name"),
        required=False,
    )
    city = forms.ModelChoiceField(
        queryset=City.objects.order_by("city_name"),
        required=False,
    )
    gender = forms.ChoiceField(
        choices=(("", "All genders"), *School.GENDER_CHOICES),
        required=False,
    )

    def filter_queryset(self):
        schools = School.objects.all().order_by("school_name")
        if self.cleaned_data["school_type"]:
            schools = schools.filter(school_types=self.cleaned_data["school_type"])
        if self.cleaned_data["board"]:
            schools = schools.filter(boards=self.cleaned_data["board"])
        if self.cleaned_data["state"]:
            schools = schools.filter(state=self.cleaned_data["state"])
        if self.cleaned_data["city"]:
            schools = schools.filter(city=self.cleaned_data["city"])
        if self.cleaned_data["gender"]:
            schools = schools.filter(gender=self.cleaned_data["gender"])
        return schools.distinct()


class BulkSchoolViewCountSelectionForm(forms.Form):
    MAX_BASELINE_COUNT = 9_223_372_036_854_775_807
    COUNT_MODES = (
        ("shared", "Use one baseline count for all selected schools"),
        ("individual", "Enter a separate baseline count for each school"),
    )

    selected_school_ids = forms.ModelMultipleChoiceField(
        queryset=School.objects.none(),
        required=False,
        label="Schools",
        help_text="Use Ctrl/Command to select multiple schools, or select all filtered schools.",
        widget=forms.SelectMultiple(attrs={"size": 20}),
    )
    select_all_filtered = forms.BooleanField(
        required=False,
        label="Select all schools matching the filters",
    )
    count_mode = forms.ChoiceField(choices=COUNT_MODES, initial="shared")
    shared_baseline_count = forms.IntegerField(
        required=False,
        min_value=0,
        max_value=MAX_BASELINE_COUNT,
        label="Baseline count",
    )
    correction_reason = forms.CharField(
        required=True,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    documentation = forms.CharField(
        required=True,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def __init__(self, *args, school_queryset=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.school_queryset = (
            school_queryset if school_queryset is not None else School.objects.none()
        )
        self.fields["selected_school_ids"].queryset = self.school_queryset

    def clean_correction_reason(self):
        reason = self.cleaned_data["correction_reason"].strip()
        if not reason:
            raise forms.ValidationError("A correction reason is required.")
        return reason

    def clean_documentation(self):
        documentation = self.cleaned_data["documentation"].strip()
        if not documentation:
            raise forms.ValidationError("Supporting documentation is required.")
        return documentation

    def clean(self):
        cleaned_data = super().clean()
        if any(name in self.errors for name in (
            "selected_school_ids",
            "select_all_filtered",
            "count_mode",
            "shared_baseline_count",
        )):
            return cleaned_data

        if cleaned_data.get("select_all_filtered"):
            schools = list(self.school_queryset)
        else:
            schools = list(cleaned_data.get("selected_school_ids", ()))
        if not schools:
            raise forms.ValidationError("Select at least one school.")

        count_mode = cleaned_data["count_mode"]
        if count_mode == "shared":
            baseline_count = cleaned_data.get("shared_baseline_count")
            if baseline_count is None:
                self.add_error(
                    "shared_baseline_count",
                    "Enter a baseline count for the selected schools.",
                )
                return cleaned_data
            cleaned_data["baseline_rows"] = [
                (school, baseline_count) for school in schools
            ]
            return cleaned_data

        count_field = forms.IntegerField(
            min_value=0,
            max_value=self.MAX_BASELINE_COUNT,
        )
        rows = []
        errors = []
        for school in schools:
            field_name = f"baseline_count_{school.pk}"
            try:
                baseline_count = count_field.clean(self.data.get(field_name))
            except ValidationError as error:
                errors.extend(
                    f"{school.school_name}: {message}" for message in error.messages
                )
                continue
            rows.append((school, baseline_count))
        if errors:
            raise forms.ValidationError(errors)
        cleaned_data["baseline_rows"] = rows
        return cleaned_data


@admin.register(SchoolViewCountBaseline)
class SchoolViewCountBaselineAdmin(admin.ModelAdmin):
    form = SchoolViewCountBaselineForm
    change_list_template = "admin/schools/schoolviewcountbaseline/change_list.html"
    list_display = ("school", "baseline_count", "updated_at")
    search_fields = ("school__school_name", "school__school_code")
    autocomplete_fields = ("school",)
    readonly_fields = ("updated_at",)

    def _allowed(self, request):
        return bool(
            request.user.is_superuser
            or getattr(request.user, "role", None) == User.ROLE_SUPER_ADMIN
        )

    def has_module_permission(self, request):
        return self._allowed(request)

    def has_view_permission(self, request, obj=None):
        return self._allowed(request)

    def has_add_permission(self, request):
        return self._allowed(request)

    def has_change_permission(self, request, obj=None):
        return self._allowed(request)

    def has_delete_permission(self, request, obj=None):
        return False

    def get_urls(self):
        opts = self.model._meta
        custom_urls = [
            path(
                "bulk-update/",
                self.admin_site.admin_view(self.bulk_update_view),
                name=f"{opts.app_label}_{opts.model_name}_bulk_update",
            ),
        ]
        return custom_urls + super().get_urls()

    def bulk_update_view(self, request):
        if not self._allowed(request):
            return HttpResponseForbidden()

        filter_form = SchoolViewCountFilterForm(
            request.POST if request.method == "POST" else request.GET,
        )
        filters_valid = filter_form.is_valid()
        school_queryset = (
            filter_form.filter_queryset()
            if filters_valid
            else School.objects.none()
        )
        form = BulkSchoolViewCountSelectionForm(
            request.POST if request.method == "POST" and request.POST.get("input_mode") != "csv" else None,
            school_queryset=school_queryset,
        )
        csv_form = BulkSchoolViewCountBaselineForm(
            request.POST if request.method == "POST" and (
                request.POST.get("input_mode") == "csv"
                or "source_rows" in request.POST
            ) else None,
        )
        is_csv_submission = request.method == "POST" and (
            request.POST.get("input_mode") == "csv"
            or "source_rows" in request.POST
        )
        submitted_form = csv_form if is_csv_submission else form
        if request.method == "POST" and filters_valid and submitted_form.is_valid():
            from .engagement import correct_historical_view_baseline

            rows = (
                csv_form.cleaned_data["source_rows"]
                if is_csv_submission
                else form.cleaned_data["baseline_rows"]
            )
            with transaction.atomic():
                for school, baseline_count in rows:
                    correct_historical_view_baseline(
                        school,
                        baseline_count,
                        submitted_form.cleaned_data["correction_reason"],
                        submitted_form.cleaned_data["documentation"],
                        request.user,
                    )
            self.message_user(
                request,
                f"Updated verified view baselines for {len(rows)} schools.",
                messages.SUCCESS,
            )
            return redirect(
                reverse(f"admin:{self.model._meta.app_label}_{self.model._meta.model_name}_changelist"),
            )

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "form": form,
            "csv_form": csv_form,
            "filter_form": filter_form,
            "initial_counts": {
                str(school.pk): request.POST.get(f"baseline_count_{school.pk}", "")
                for school in school_queryset
            },
            "title": "Bulk set verified historical view baselines",
        }
        return render(
            request,
            "admin/schools/schoolviewcountbaseline/bulk_update.html",
            context,
        )

    def save_model(self, request, obj, form, change):
        from .engagement import correct_historical_view_baseline

        with transaction.atomic():
            correct_historical_view_baseline(
                obj.school,
                obj.baseline_count,
                form.cleaned_data["correction_reason"],
                obj.documentation,
                request.user,
            )
            obj.refresh_from_db()


@admin.register(SchoolViewCountAudit)
class SchoolViewCountAuditAdmin(admin.ModelAdmin):
    list_display = (
        "school",
        "previous_total",
        "corrected_total",
        "administrator",
        "created_at",
    )
    list_filter = ("created_at",)
    search_fields = ("school__school_name", "reason", "documentation")
    readonly_fields = tuple(field.name for field in SchoolViewCountAudit._meta.fields)

    def changelist_view(self, request, extra_context=None):
        if request.GET.get("corrections") == "1":
            return super().changelist_view(request, extra_context)
        if not self.has_view_permission(request):
            raise PermissionDenied

        school_id = request.GET.get("school")
        history_school = None
        history_events = []
        rows = []
        if school_id:
            try:
                school_pk = School._meta.pk.to_python(school_id)
            except ValidationError as error:
                raise Http404("School view history not found.") from error
            history_school = get_object_or_404(School, pk=school_pk)
            history_queryset = SchoolEngagement.objects.filter(
                school=history_school,
                event_type=SchoolEngagement.EVENT_SCHOOL_VIEW,
            ).order_by("-occurred_at")
            page = Paginator(history_queryset, 50).get_page(request.GET.get("page"))
            history_events = page.object_list
            tracked_count = page.paginator.count
            baseline_count = (
                SchoolViewCountBaseline.objects.filter(school=history_school)
                .values_list("baseline_count", flat=True)
                .first()
                or 0
            )
            actual_count = tracked_count + baseline_count
        else:
            grouped_schools = (
                SchoolEngagement.objects.filter(
                    event_type=SchoolEngagement.EVENT_SCHOOL_VIEW,
                )
                .values("school_id", "school__school_name")
                .annotate(
                    tracked_count=Count("event_id"),
                    latest_view=Max("occurred_at"),
                )
                .order_by("-latest_view", "school__school_name")
            )
            page = Paginator(grouped_schools, 50).get_page(request.GET.get("page"))
            school_rows = list(page.object_list)
            school_ids = {row["school_id"] for row in school_rows}
            baselines = dict(
                SchoolViewCountBaseline.objects.filter(school_id__in=school_ids)
                .values_list("school_id", "baseline_count")
            )
            rows = [
                {
                    **row,
                    "actual_count": row["tracked_count"] + baselines.get(row["school_id"], 0),
                    "history_url": f"{request.path}?school={row['school_id']}",
                }
                for row in school_rows
            ]
            tracked_count = SchoolEngagement.objects.filter(
                event_type=SchoolEngagement.EVENT_SCHOOL_VIEW,
            ).count()
            actual_count = None

        context = {
            **self.admin_site.each_context(request),
            "title": "Live school view audit",
            "opts": self.model._meta,
            "rows": rows,
            "history_school": history_school,
            "history_events": history_events,
            "school_tracked_count": tracked_count if history_school else None,
            "school_actual_count": actual_count,
            "page": page,
            "tracked_view_count": tracked_count,
            "corrections_url": f"{request.path}?corrections=1",
            "audit_url": request.path,
        }
        return TemplateResponse(
            request,
            "admin/schools/schoolviewcountaudit/live_view_audit.html",
            context,
        )

    def _allowed(self, request):
        return bool(
            request.user.is_superuser
            or getattr(request.user, "role", None) == User.ROLE_SUPER_ADMIN
        )

    def has_module_permission(self, request):
        return self._allowed(request)

    def has_view_permission(self, request, obj=None):
        return self._allowed(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return bool(
            request.user.is_superuser
            or getattr(request.user, "role", None) == User.ROLE_SUPER_ADMIN
        )

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SchoolCountDisplayAudit)
class SchoolCountDisplayAuditAdmin(admin.ModelAdmin):
    list_display = (
        "school",
        "previous_review_count",
        "new_review_count",
        "previous_view_count",
        "new_view_count",
        "previous_rating",
        "new_rating",
        "new_rating_enabled",
        "administrator",
        "created_at",
    )
    list_filter = (
        "created_at",
        "previous_review_count_enabled",
        "new_review_count_enabled",
        "previous_view_count_enabled",
        "new_view_count_enabled",
        "previous_rating_enabled",
        "new_rating_enabled",
    )
    search_fields = (
        "school__school_name",
        "school__school_code",
        "reason",
        "documentation",
    )
    readonly_fields = tuple(
        field.name for field in SchoolCountDisplayAudit._meta.fields
    )

    def has_module_permission(self, request):
        return _is_count_display_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return _is_count_display_admin(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


def _is_platform_promotion_admin(user, permission=None):
    if not getattr(user, "is_authenticated", False):
        return False
    if (
        getattr(user, "is_superuser", False)
        or getattr(user, "role", None) == User.ROLE_SUPER_ADMIN
    ):
        return True
    if getattr(user, "role", None) != User.ROLE_STAFF_ADMIN:
        return False
    return permission in (None, "view") and user.has_perm(
        "schools.view_featuredpromotion"
    )


@admin.register(PromotionPackage)
class PromotionPackageAdmin(admin.ModelAdmin):
    list_display = (
        "package_name",
        "package_code",
        "default_reach_target",
        "is_active",
        "updated_at",
    )
    list_filter = ("is_active",)
    search_fields = ("package_name", "package_code", "description")
    readonly_fields = ("created_at", "updated_at")

    def has_module_permission(self, request):
        return _is_platform_promotion_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return _is_platform_promotion_admin(request.user, "view")

    def has_add_permission(self, request):
        return (
            request.user.is_superuser
            or getattr(request.user, "role", None) == User.ROLE_SUPER_ADMIN
        )

    def has_change_permission(self, request, obj=None):
        return (
            request.user.is_superuser
            or getattr(request.user, "role", None) == User.ROLE_SUPER_ADMIN
        )

    def has_delete_permission(self, request, obj=None):
        return False


class FeaturedPromotionAdminForm(forms.ModelForm):
    banner_upload = forms.ImageField(
        required=False,
        help_text=(
            "Upload a promotional image. It is resized to at most 1600px, "
            "saved as WebP, watermarked, and stored in Cloudflare R2. "
            "Leave this empty to keep or paste an existing image address."
        ),
    )

    class Meta:
        model = FeaturedPromotion
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.optimized_banner: bytes | None = None

    def clean_banner_upload(self):
        upload = self.cleaned_data.get("banner_upload")
        if not upload:
            return upload

        from .images import optimize_school_image

        try:
            upload.seek(0)
            self.optimized_banner = optimize_school_image(
                upload.read(),
                add_watermark=True,
            )
        except ValidationError as error:
            raise forms.ValidationError(error.messages) from error
        finally:
            upload.seek(0)
        return upload

    def clean(self):
        cleaned_data = super().clean()
        package = cleaned_data.get("package")
        reach_target = cleaned_data.get("reach_target")
        if (
            package
            and package.pk != self.instance.package_id
            and not reach_target
        ):
            cleaned_data["reach_target"] = package.default_reach_target
        upload = cleaned_data.get("banner_upload")
        starts_on = cleaned_data.get("starts_on")
        ends_on = cleaned_data.get("ends_on")
        if (
            self.errors
            or not upload
            or self.optimized_banner is None
            or (starts_on and ends_on and ends_on < starts_on)
        ):
            return cleaned_data

        from uuid import uuid4

        try:
            stored_name = default_storage.save(
                f"schools/promos/{uuid4().hex}.webp",
                ContentFile(self.optimized_banner),
            )
            cleaned_data["banner_url"] = default_storage.url(stored_name)
        except (
            BotoCoreError,
            ClientError,
            OSError,
            SuspiciousFileOperation,
            ValueError,
        ):
            logger.exception("Could not store a featured promotion banner")
            self.add_error(
                "banner_upload",
                "The banner was processed but could not be saved to Cloudflare R2. "
                "Check the configuration and confirm the token has Object Read & "
                "Write permission for the configured bucket.",
            )
        return cleaned_data


@admin.register(FeaturedPromotion)
class FeaturedPromotionAdmin(admin.ModelAdmin):
    form = FeaturedPromotionAdminForm
    autocomplete_fields = ("school", "package")
    list_select_related = ("school", "school__city", "package")
    list_display = (
        "school",
        "campaign_name",
        "package",
        "label",
        "payment_status",
        "priority",
        "reach_target",
        "reach_count",
        "is_active",
        "starts_on",
        "ends_on",
        "updated_at",
    )
    list_filter = (
        "label",
        "payment_status",
        "is_active",
        "featured_placement_enabled",
        "sponsored_placement_enabled",
        "package",
    )
    search_fields = (
        "school__school_name",
        "school__school_code",
        "campaign_name",
        "description",
    )
    ordering = ("-priority", "school__school_name")
    readonly_fields = (
        "created_at",
        "updated_at",
        "reach_count",
        "banner_preview",
    )
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "school",
                    "campaign_name",
                    "package",
                    "reach_target",
                    "campaign_notes",
                    "label",
                    "payment_status",
                    "heading",
                    "description",
                    "highlights",
                    "banner_upload",
                    "banner_url",
                    "banner_preview",
                )
            },
        ),
        (
            "Schedule",
            {
                "fields": (
                    "is_active",
                    "priority",
                    "featured_placement_enabled",
                    "sponsored_placement_enabled",
                    "homepage_featured_enabled",
                    "listing_pages_enabled",
                    "promotional_banner_enabled",
                    "sponsored_section_enabled",
                    "search_results_enabled",
                    "sponsored_badge_enabled",
                    "starts_on",
                    "ends_on",
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )

    def has_module_permission(self, request):
        return _is_platform_promotion_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return (
            _is_platform_promotion_admin(request.user, "view")
            or _is_platform_promotion_admin(request.user, "change")
        )

    def has_add_permission(self, request):
        return _is_platform_promotion_admin(request.user, "add")

    def has_change_permission(self, request, obj=None):
        return _is_platform_promotion_admin(request.user, "change")

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        with transaction.atomic():
            previous_configuration = {}
            if change:
                previous = FeaturedPromotion.objects.select_for_update().get(
                    pk=obj.pk
                )
                previous_configuration = previous.configuration_snapshot()
            super().save_model(request, obj, form, change)
            new_configuration = obj.configuration_snapshot()
            FeaturedPromotionHistory.objects.create(
                promotion=obj,
                school=obj.school,
                package=obj.package,
                package_name=obj.package.package_name if obj.package_id else "",
                reach_target=obj.reach_target,
                campaign_notes=obj.campaign_notes,
                campaign_name=obj.campaign_name,
                heading=obj.heading,
                description=obj.description,
                highlights=obj.highlights,
                banner_url=obj.banner_url,
                label=obj.label,
                payment_status=obj.payment_status,
                priority=obj.priority,
                is_active=obj.is_active,
                starts_on=obj.starts_on,
                ends_on=obj.ends_on,
                previous_configuration=previous_configuration,
                new_configuration=new_configuration,
                recorded_by=request.user,
            )

    @admin.display(description="Banner preview")
    def banner_preview(self, obj):
        if obj is None or obj.pk is None:
            return "Save the promotion to preview its school and banner."
        location = ", ".join(
            value
            for value in (
                getattr(obj.school.city, "city_name", ""),
                getattr(obj.school.state, "state_name", ""),
            )
            if value
        ) or "Location not set"
        highlights = [
            item.strip()
            for item in (obj.highlights or "").splitlines()
            if item.strip()
        ][:4]
        highlight_list = format_html_join(
            "",
            "<li>{}</li>",
            ((item,) for item in highlights),
        )
        return format_html(
            '<div style="max-width:520px"><strong>{}</strong><p>{} · {}</p>'
            '<p>{}</p><ul>{}</ul>{}</div>',
            obj.heading or obj.school.school_name,
            location,
            obj.get_label_display(),
            obj.description or "No promotional description",
            highlight_list,
            media_preview_html(obj.banner_url),
        )


@admin.register(FeaturedPromotionHistory)
class FeaturedPromotionHistoryAdmin(admin.ModelAdmin):
    list_select_related = ("school", "package", "recorded_by")
    list_display = (
        "school",
        "campaign_name",
        "package_name",
        "reach_target",
        "label",
        "payment_status",
        "priority",
        "recorded_by",
        "recorded_at",
    )
    list_filter = ("label", "payment_status", "recorded_at")
    search_fields = ("school__school_name", "campaign_name")
    readonly_fields = tuple(
        field.name for field in FeaturedPromotionHistory._meta.fields
    )

    def has_add_permission(self, request):
        return False

    def has_module_permission(self, request):
        return _is_platform_promotion_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return _is_platform_promotion_admin(request.user, "view")

    def has_change_permission(self, request, obj=None):
        return _is_platform_promotion_admin(request.user, "view")

    def has_delete_permission(self, request, obj=None):
        return False


class SchoolClaimReviewForm(forms.Form):
    ACTIONS = [
        ("APPROVE", "Approve claim"),
        ("REJECT", "Reject claim"),
        ("REQUEST_DOCUMENTS", "Request additional documents"),
        ("INTERNAL_NOTE", "Add internal review note"),
    ]

    action = forms.ChoiceField(choices=ACTIONS)
    note = forms.CharField(
        max_length=2000,
        widget=forms.Textarea(attrs={"rows": 4}),
        help_text="Required note. Internal review notes are visible only to Super Admins.",
    )


class SchoolOwnershipRevocationForm(forms.Form):
    note = forms.CharField(
        max_length=1000,
        widget=forms.Textarea(attrs={"rows": 4}),
        label="Revocation reason",
    )


class SchoolOwnershipSuspensionForm(forms.Form):
    reason = forms.CharField(
        min_length=1,
        max_length=1000,
        strip=True,
        widget=forms.Textarea(attrs={"rows": 4}),
        label="Suspension reason",
    )


class SchoolOwnershipReinstatementForm(forms.Form):
    note = forms.CharField(
        required=False,
        max_length=1000,
        widget=forms.Textarea(attrs={"rows": 4}),
        label="Internal reinstatement note",
    )


@admin.register(SchoolClaimRequest)
class SchoolClaimRequestAdmin(admin.ModelAdmin):
    change_list_template = "admin/schools/school_claim_request/change_list.html"
    list_display = (
        "school_identity",
        "applicant_identity",
        "contact_summary",
        "status_badge",
        "conflict_badge",
        "submitted_at",
        "review_link",
    )
    list_filter = ("status", "conflict_detected")
    search_fields = (
        "school__school_name",
        "applicant_name",
        "official_email",
        "mobile_number",
    )
    list_select_related = ("school", "applicant", "reviewed_by")
    list_per_page = 20
    date_hierarchy = "submitted_at"
    readonly_fields = tuple(field.name for field in SchoolClaimRequest._meta.fields)
    ordering = ("status", "-submitted_at")

    def changelist_view(self, request, extra_context=None):
        extra_context = dict(extra_context or {})
        if self.has_view_permission(request):
            extra_context["claim_queue_counts"] = SchoolClaimRequest.objects.aggregate(
                total=Count("pk"),
                pending=Count("pk", filter=Q(status=SchoolClaimRequest.STATUS_PENDING)),
                needs_info=Count("pk", filter=Q(status=SchoolClaimRequest.STATUS_NEEDS_INFO)),
                approved=Count("pk", filter=Q(status=SchoolClaimRequest.STATUS_APPROVED)),
                rejected=Count("pk", filter=Q(status=SchoolClaimRequest.STATUS_REJECTED)),
            )
        return super().changelist_view(request, extra_context=extra_context)

    def get_urls(self):
        custom = [
            path(
                "<uuid:claim_id>/review/",
                self.admin_site.admin_view(self.review_view),
                name="schools_schoolclaimrequest_review",
            ),
            path(
                "<uuid:claim_id>/documents/<uuid:document_id>/",
                self.admin_site.admin_view(self.document_view),
                name="schools_schoolclaimrequest_document",
            ),
        ]
        return custom + super().get_urls()

    @admin.display(description="School", ordering="school__school_name")
    def school_identity(self, obj):
        return format_html(
            '<strong class="claim-queue__primary">{}</strong>'
            '<small class="claim-queue__secondary">Listing ID: {}</small>',
            obj.school.school_name,
            obj.school_id,
        )

    @admin.display(description="Applicant", ordering="applicant_name")
    def applicant_identity(self, obj):
        return format_html(
            '<strong class="claim-queue__primary">{}</strong>'
            '<small class="claim-queue__secondary">{}</small>',
            obj.applicant_name,
            obj.get_designation_display(),
        )

    @admin.display(description="Contact")
    def contact_summary(self, obj):
        return format_html(
            '<a class="claim-queue__email" href="mailto:{}">{}</a>'
            '<small class="claim-queue__secondary">{}</small>',
            obj.official_email,
            obj.official_email,
            obj.mobile_number,
        )

    @admin.display(description="Claim status", ordering="status")
    def status_badge(self, obj):
        status_styles = {
            SchoolClaimRequest.STATUS_PENDING: "pending",
            SchoolClaimRequest.STATUS_NEEDS_INFO: "needs-info",
            SchoolClaimRequest.STATUS_APPROVED: "approved",
            SchoolClaimRequest.STATUS_REJECTED: "rejected",
        }
        return format_html(
            '<span class="school-claim-status school-claim-status--{}">{}</span>',
            status_styles.get(obj.status, "unknown"),
            obj.get_status_display(),
        )

    @admin.display(description="Conflict", ordering="conflict_detected")
    def conflict_badge(self, obj):
        if obj.conflict_detected:
            return format_html(
                '<span class="school-claim-conflict">Conflict flagged</span>',
            )
        return format_html(
            '<span class="school-claim-clear">{}</span>',
            "No conflict",
        )

    @admin.display(description="Review")
    def review_link(self, obj):
        return format_html(
            '<a class="school-claim-review-link" href="{}">Review application <span aria-hidden="true">&rarr;</span></a>',
            reverse("admin:schools_schoolclaimrequest_review", args=[obj.pk]),
        )

    def review_view(self, request, claim_id):
        if not self.has_view_permission(request):
            return HttpResponseForbidden()
        claim = get_object_or_404(
            SchoolClaimRequest.objects.select_related(
                "school", "applicant", "reviewed_by"
            ).prefetch_related(
                "documents", "verifications", "audit_events__actor"
            ),
            pk=claim_id,
        )
        form = SchoolClaimReviewForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            from .claims import transition_claim

            try:
                transition_claim(
                    claim_id=claim.pk,
                    actor=request.user,
                    action=form.cleaned_data["action"],
                    note=form.cleaned_data["note"],
                )
            except (APIException, IntegrityError, SchoolClaimRequest.DoesNotExist) as error:
                messages.error(request, str(error))
            else:
                messages.success(request, "The school claim review was saved.")
                return redirect(
                    reverse("admin:schools_schoolclaimrequest_review", args=[claim.pk])
                )
        documents = [
            {
                "document": document,
                "url": reverse(
                    "admin:schools_schoolclaimrequest_document",
                    args=[claim.pk, document.pk],
                ),
            }
            for document in claim.documents.all()
        ]
        context = {
            **self.admin_site.each_context(request),
            "title": f"School claim: {claim.school.school_name}",
            "opts": self.model._meta,
            "claim": claim,
            "documents": documents,
            "verifications": claim.verifications.all(),
            "events": claim.audit_events.all(),
            "review_form": form,
            "show_save": False,
        }
        return TemplateResponse(
            request,
            "admin/schools/school_claim_request/review.html",
            context,
        )

    def document_view(self, request, claim_id, document_id):
        if not self.has_view_permission(request):
            return HttpResponseForbidden()
        document = get_object_or_404(
            SchoolClaimDocument.objects.filter(claim_id=claim_id),
            pk=document_id,
        )
        response = FileResponse(
            document.file.open("rb"),
            as_attachment=True,
            filename=document.original_name.replace("\\", "/").rsplit("/", 1)[-1],
            content_type=document.content_type,
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response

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


@admin.register(SchoolOwnership)
class SchoolOwnershipAdmin(admin.ModelAdmin):
    list_display = (
        "school",
        "user",
        "designation",
        "status",
        "approved_by",
        "approved_at",
        "access_actions",
    )
    list_filter = ("status", "approval_source")
    search_fields = ("school__school_name", "user__email", "user__username")
    list_select_related = ("school", "user", "approved_by")
    readonly_fields = tuple(field.name for field in SchoolOwnership._meta.fields)

    def get_urls(self):
        custom = [
            path(
                "<uuid:ownership_id>/suspend/",
                self.admin_site.admin_view(self.suspend_view),
                name="schools_schoolownership_suspend",
            ),
            path(
                "<uuid:ownership_id>/reinstate/",
                self.admin_site.admin_view(self.reinstate_view),
                name="schools_schoolownership_reinstate",
            ),
            path(
                "<uuid:ownership_id>/revoke/",
                self.admin_site.admin_view(self.revoke_view),
                name="schools_schoolownership_revoke",
            ),
        ]
        return custom + super().get_urls()

    @admin.display(description="Access actions")
    def access_actions(self, obj):
        if obj.status == SchoolOwnership.STATUS_ACTIVE:
            return format_html(
                '<a href="{}">Suspend</a> · <a href="{}">Revoke</a>',
                reverse("admin:schools_schoolownership_suspend", args=[obj.pk]),
                reverse("admin:schools_schoolownership_revoke", args=[obj.pk]),
            )
        if obj.status == SchoolOwnership.STATUS_SUSPENDED:
            return format_html(
                '<a href="{}">Reinstate</a> · <a href="{}">Revoke</a>',
                reverse("admin:schools_schoolownership_reinstate", args=[obj.pk]),
                reverse("admin:schools_schoolownership_revoke", args=[obj.pk]),
            )
        return "—"

    def suspend_view(self, request, ownership_id):
        if not self.has_view_permission(request):
            return HttpResponseForbidden()
        ownership = get_object_or_404(
            SchoolOwnership.objects.select_related("school", "user"),
            pk=ownership_id,
        )
        form = SchoolOwnershipSuspensionForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            from .claims import suspend_ownership

            try:
                suspend_ownership(
                    ownership_id=ownership.pk,
                    actor=request.user,
                    reason=form.cleaned_data["reason"],
                )
            except (APIException, IntegrityError, SchoolOwnership.DoesNotExist) as error:
                messages.error(request, str(error))
            else:
                messages.success(request, "School administrator access was suspended.")
                return redirect(reverse("admin:schools_schoolownership_changelist"))
        context = {
            **self.admin_site.each_context(request),
            "title": f"Suspend access: {ownership.user}",
            "opts": self.model._meta,
            "ownership": ownership,
            "form": form,
            "warning": "The administrator will immediately lose access to this school. Its public profile and data will not be changed.",
            "submit_label": "Suspend access",
            "submit_class": "deletelink",
        }
        return TemplateResponse(
            request,
            "admin/schools/school_claim_request/ownership_access.html",
            context,
        )

    def reinstate_view(self, request, ownership_id):
        if not self.has_view_permission(request):
            return HttpResponseForbidden()
        ownership = get_object_or_404(
            SchoolOwnership.objects.select_related("school", "user"),
            pk=ownership_id,
        )
        form = SchoolOwnershipReinstatementForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            from .claims import reinstate_ownership

            try:
                reinstate_ownership(
                    ownership_id=ownership.pk,
                    actor=request.user,
                    note=form.cleaned_data["note"],
                )
            except (APIException, IntegrityError, SchoolOwnership.DoesNotExist) as error:
                messages.error(request, str(error))
            else:
                messages.success(request, "School administrator access was reinstated.")
                return redirect(reverse("admin:schools_schoolownership_changelist"))
        context = {
            **self.admin_site.each_context(request),
            "title": f"Reinstate access: {ownership.user}",
            "opts": self.model._meta,
            "ownership": ownership,
            "form": form,
            "warning": "This administrator will regain access to the existing school workspace.",
            "submit_label": "Reinstate access",
            "submit_class": "default",
        }
        return TemplateResponse(
            request,
            "admin/schools/school_claim_request/ownership_access.html",
            context,
        )

    def revoke_view(self, request, ownership_id):
        if not self.has_view_permission(request):
            return HttpResponseForbidden()
        ownership = get_object_or_404(
            SchoolOwnership.objects.select_related("school", "user"),
            pk=ownership_id,
        )
        form = SchoolOwnershipRevocationForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            from .claims import revoke_ownership

            try:
                revoke_ownership(
                    ownership_id=ownership.pk,
                    actor=request.user,
                    note=form.cleaned_data["note"],
                )
            except (APIException, IntegrityError, SchoolOwnership.DoesNotExist) as error:
                messages.error(request, str(error))
            else:
                messages.success(request, "School administrator access was revoked.")
                return redirect(reverse("admin:schools_schoolownership_changelist"))
        context = {
            **self.admin_site.each_context(request),
            "title": f"Revoke access: {ownership.user}",
            "opts": self.model._meta,
            "ownership": ownership,
            "form": form,
        }
        return TemplateResponse(
            request,
            "admin/schools/school_claim_request/revoke.html",
            context,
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


@admin.register(SchoolClaimAuditEvent)
class SchoolClaimAuditEventAdmin(admin.ModelAdmin):
    list_display = ("claim", "action", "actor", "previous_status", "new_status", "created_at")
    list_filter = ("action", "created_at")
    search_fields = ("claim__school__school_name", "claim__applicant_name", "note")
    list_select_related = ("claim", "actor")
    readonly_fields = tuple(field.name for field in SchoolClaimAuditEvent._meta.fields)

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


@admin.register(SchoolClaimVerification)
class SchoolClaimVerificationAdmin(admin.ModelAdmin):
    list_display = ("claim", "method", "target", "status", "verified_by", "verified_at")
    list_filter = ("method", "status", "created_at")
    search_fields = ("claim__school__school_name", "claim__applicant_name", "target")
    list_select_related = ("claim", "verified_by")
    readonly_fields = tuple(field.name for field in SchoolClaimVerification._meta.fields)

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


@admin.register(SchoolOwnershipAuditEvent)
class SchoolOwnershipAuditEventAdmin(admin.ModelAdmin):
    list_display = ("ownership", "action", "actor", "previous_status", "new_status", "created_at")
    list_filter = ("action", "created_at")
    search_fields = ("ownership__school__school_name", "ownership__user__email", "note")
    list_select_related = ("ownership__school", "ownership__user", "actor")
    readonly_fields = tuple(field.name for field in SchoolOwnershipAuditEvent._meta.fields)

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
