"""Enquiry management endpoints for school admins and platform admins.

Contact fields are filled only after viewer_can_see_contacts. The browser
cannot send a subscription flag that changes this.
"""
import csv
import io
from datetime import datetime, time

from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.admissions.audit import record_enquiry_access
from apps.admissions.models import AdmissionEnquiry, EnquiryAccessEvent, EnquiryInternalNote
from apps.notifications.models import EmailDelivery
from apps.subscriptions.access import (
    CONTACT_LOCKED_LABEL,
    subscription_summary,
    viewer_can_see_contacts,
)
from apps.users.models import User
from apps.users.permissions import IsStaffAdmin, IsVerifiedSchoolAdmin

from .views import _enquiry_row, _school_admin_school, no_store


def _platform(user):
    return bool(
        getattr(user, "is_authenticated", False)
        and (
            getattr(user, "is_superuser", False)
            or getattr(user, "role", None) in (User.ROLE_SUPER_ADMIN, User.ROLE_STAFF_ADMIN)
        )
    )


def _base_queryset():
    return AdmissionEnquiry.objects.select_related(
        "school",
        "school__city",
        "school__state",
        "parent_profile__user",
        "child",
        "applying_for_grade",
        "academic_year",
    )


def _apply_filters(qs, params, *, include_contact_search):
    status = (params.get("status") or "").strip()
    if status:
        qs = qs.filter(status=status)
    school = (params.get("school") or "").strip()
    if school:
        qs = qs.filter(school_id=school)
    plan = (params.get("plan") or "").strip()
    if plan:
        qs = qs.filter(school__lead_subscriptions__plan__name__icontains=plan).distinct()
    subscription_status = (params.get("subscription_status") or "").strip()
    if subscription_status == "NONE":
        qs = qs.exclude(
            school__lead_subscriptions__status="ACTIVE",
            school__lead_subscriptions__expires_at__gt=timezone.now(),
        )
    elif subscription_status:
        qs = qs.filter(school__lead_subscriptions__status=subscription_status).distinct()
    start = parse_date(params.get("date_from") or "")
    end = parse_date(params.get("date_to") or "")
    if start:
        qs = qs.filter(created_at__gte=timezone.make_aware(datetime.combine(start, time.min)))
    if end:
        qs = qs.filter(created_at__lte=timezone.make_aware(datetime.combine(end, time.max)))
    term = (params.get("q") or params.get("search") or "").strip()
    if term:
        query = (
            Q(enquiry_code__icontains=term)
            | Q(guest_full_name__icontains=term)
            | Q(message__icontains=term)
            | Q(school__school_name__icontains=term)
            | Q(source__icontains=term)
        )
        if include_contact_search:
            query |= (
                Q(guest_email__icontains=term)
                | Q(guest_phone__icontains=term)
                | Q(parent_profile__user__email__icontains=term)
                | Q(parent_profile__user__phone__icontains=term)
            )
        qs = qs.filter(query)
    return qs


def _notification_summary(deliveries):
    ranks = {"FAILED": 0, "PENDING": 1, "PARTIAL": 2, "ACCEPTED": 3, "DELIVERED": 4}

    def rollup(rows):
        if not rows:
            return "NONE"
        statuses = {row.status for row in rows}
        if statuses <= {"ACCEPTED", "DELIVERED"}:
            return "ACCEPTED" if "ACCEPTED" in statuses and "DELIVERED" not in statuses else (
                "DELIVERED" if statuses == {"DELIVERED"} else "ACCEPTED"
            )
        if "FAILED" in statuses and statuses & {"ACCEPTED", "DELIVERED"}:
            return "PARTIAL"
        if "FAILED" in statuses:
            return "FAILED"
        if "PENDING" in statuses:
            return "PENDING"
        return sorted(statuses, key=lambda item: ranks.get(item, 9))[0]

    grouped = {"PARENT": [], "SCHOOL": [], "PLATFORM": []}
    for row in deliveries:
        grouped.setdefault(row.audience or "", []).append(row)
    return {
        "parent": rollup(grouped.get("PARENT", [])),
        "school": rollup(grouped.get("SCHOOL", [])),
        "platform": rollup(grouped.get("PLATFORM", [])),
    }


def _managed_row(enquiry, user, deliveries, summaries):
    include_contacts = viewer_can_see_contacts(user, enquiry)
    row = _enquiry_row(enquiry, include_contacts=include_contacts)
    school = enquiry.school
    if school.pk not in summaries:
        summaries[school.pk] = subscription_summary(school)
    summary = summaries[school.pk]
    row["subscription_status"] = summary["status"]
    row["subscription_plan"] = summary["plan_name"]
    row["subscription_active"] = summary["subscription_active"]
    row["view_parent_contact_details"] = summary["view_parent_contact_details"]
    row["email_notifications"] = _notification_summary(deliveries)
    return row


def _page(qs, params):
    try:
        offset = max(0, int(params.get("offset") or 0))
    except (TypeError, ValueError):
        offset = 0
    try:
        limit = min(100, max(1, int(params.get("limit") or 50)))
    except (TypeError, ValueError):
        limit = 50
    count = qs.count()
    rows = list(qs.order_by("-created_at")[offset:offset + limit])
    return count, rows


def _load_deliveries(enquiry_ids):
    grouped = {}
    if not enquiry_ids:
        return grouped
    for delivery in EmailDelivery.objects.filter(enquiry_id__in=enquiry_ids):
        grouped.setdefault(delivery.enquiry_id, []).append(delivery)
    return grouped


def _notes(enquiry):
    return [
        {
            "note_id": str(note.note_id),
            "body": note.body,
            "created_at": note.created_at,
            "author_name": (
                note.author.get_full_name().strip() or note.author.username
                if note.author_id
                else "BoardingEdu"
            ),
        }
        for note in enquiry.internal_notes.select_related("author")
    ]


def _csv(enquiries, user):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([
        "Enquiry ID",
        "Parent name",
        "School",
        "Location",
        "Date",
        "Message",
        "Status",
        "Source",
        "Phone",
        "Email",
        "Subscription status",
        "Plan",
    ])
    summaries = {}
    for enquiry in enquiries:
        include = viewer_can_see_contacts(user, enquiry)
        row = _managed_row(enquiry, user, [], summaries)
        writer.writerow([
            row["enquiry_code"],
            row["parent_name"],
            row["school_name"],
            row["school_location"],
            row["created_at"].isoformat() if hasattr(row["created_at"], "isoformat") else row["created_at"],
            row["message"],
            row["status"],
            row["source"],
            row["parent_phone"] if include else CONTACT_LOCKED_LABEL,
            row["parent_email"] if include else CONTACT_LOCKED_LABEL,
            row["subscription_status"],
            row["subscription_plan"],
        ])
    return buffer.getvalue()


class SchoolEnquiryListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        school = _school_admin_school(request.user)
        if school is None and not _platform(request.user):
            return Response({"detail": "Enquiry management is for school administrators."}, status=403)
        qs = _base_queryset()
        include_contacts = _platform(request.user)
        if school is not None and not _platform(request.user):
            qs = qs.filter(school=school)
            include_contacts = False
        qs = _apply_filters(qs, request.query_params, include_contact_search=include_contacts)
        count, rows = _page(qs, request.query_params)
        deliveries = _load_deliveries([row.pk for row in rows])
        summaries = {}
        record_enquiry_access(
            actor=request.user,
            action=EnquiryAccessEvent.ACTION_LIST,
            school=school,
            details=f"{count} enquiries",
        )
        return no_store(Response({
            "count": count,
            "results": [
                _managed_row(row, request.user, deliveries.get(row.pk, []), summaries)
                for row in rows
            ],
        }))


class _EnquiryNoteMixin:
    def _enquiry_for(self, request, enquiry_id):
        qs = AdmissionEnquiry.objects.select_related("school", "parent_profile__user")
        if _platform(request.user):
            return qs.filter(enquiry_id=enquiry_id).first()
        school = _school_admin_school(request.user)
        if school is None:
            return None
        return qs.filter(enquiry_id=enquiry_id, school=school).first()


class SchoolEnquiryNotesView(APIView, _EnquiryNoteMixin):
    permission_classes = [IsVerifiedSchoolAdmin]

    def get(self, request, enquiry_id):
        enquiry = self._enquiry_for(request, enquiry_id)
        if enquiry is None:
            return Response({"detail": "Enquiry not found."}, status=404)
        record_enquiry_access(actor=request.user, action=EnquiryAccessEvent.ACTION_VIEW, enquiry=enquiry)
        return no_store(Response({"notes": _notes(enquiry)}))

    def post(self, request, enquiry_id):
        enquiry = self._enquiry_for(request, enquiry_id)
        if enquiry is None:
            return Response({"detail": "Enquiry not found."}, status=404)
        body = str(request.data.get("body") or "").strip()
        if not body:
            return Response({"detail": "Write a note before saving."}, status=400)
        EnquiryInternalNote.objects.create(enquiry=enquiry, author=request.user, body=body[:4000])
        record_enquiry_access(actor=request.user, action=EnquiryAccessEvent.ACTION_NOTE, enquiry=enquiry)
        return no_store(Response({"notes": _notes(enquiry)}))


class SchoolEnquiryExportView(APIView):
    permission_classes = [IsVerifiedSchoolAdmin]

    def get(self, request):
        school = _school_admin_school(request.user)
        if school is None:
            return Response({"detail": "Enquiry export is for school administrators."}, status=403)
        qs = _apply_filters(
            _base_queryset().filter(school=school),
            request.query_params,
            include_contact_search=False,
        )
        record_enquiry_access(
            actor=request.user,
            action=EnquiryAccessEvent.ACTION_EXPORT,
            school=school,
            details="school export",
        )
        if viewer_can_see_contacts(request.user, qs.first()) if qs.exists() else False:
            record_enquiry_access(
                actor=request.user,
                action=EnquiryAccessEvent.ACTION_CONTACT,
                school=school,
                details="export included contact details",
            )
        return no_store(Response({
            "filename": "school-enquiries.csv",
            "csv": _csv(qs.order_by("-created_at")[:1000], request.user),
        }))


class AdminEnquiryListView(APIView):
    permission_classes = [IsStaffAdmin]

    def get(self, request):
        qs = _apply_filters(_base_queryset(), request.query_params, include_contact_search=True)
        count, rows = _page(qs, request.query_params)
        deliveries = _load_deliveries([row.pk for row in rows])
        summaries = {}
        record_enquiry_access(
            actor=request.user,
            action=EnquiryAccessEvent.ACTION_LIST,
            details=f"platform {count}",
        )
        record_enquiry_access(
            actor=request.user,
            action=EnquiryAccessEvent.ACTION_CONTACT,
            details="platform list includes contact details",
        )
        return no_store(Response({
            "count": count,
            "results": [
                _managed_row(row, request.user, deliveries.get(row.pk, []), summaries)
                for row in rows
            ],
        }))


class AdminEnquiryStatusView(APIView):
    permission_classes = [IsStaffAdmin]

    def post(self, request, enquiry_id):
        status = request.data.get("status")
        allowed = {code for code, _label in AdmissionEnquiry.STATUS_CHOICES}
        if status not in allowed:
            return Response({"detail": "Choose a valid enquiry status."}, status=400)
        enquiry = _base_queryset().filter(enquiry_id=enquiry_id).first()
        if enquiry is None:
            return Response({"detail": "Enquiry not found."}, status=404)
        enquiry.status = status
        enquiry.save(update_fields=["status", "updated_at"])
        record_enquiry_access(
            actor=request.user,
            action=EnquiryAccessEvent.ACTION_STATUS,
            enquiry=enquiry,
            details=status,
        )
        return no_store(Response(_managed_row(enquiry, request.user, [], {})))


class AdminEnquiryNotesView(SchoolEnquiryNotesView):
    permission_classes = [IsStaffAdmin]


class AdminEnquiryNotificationsView(APIView):
    permission_classes = [IsStaffAdmin]

    def get(self, request, enquiry_id):
        enquiry = AdmissionEnquiry.objects.filter(enquiry_id=enquiry_id).first()
        if enquiry is None:
            return Response({"detail": "Enquiry not found."}, status=404)
        rows = []
        for delivery in enquiry.email_deliveries.all():
            rows.append({
                "delivery_id": str(delivery.delivery_id),
                "audience": delivery.audience,
                "recipient": delivery.recipient,
                "subject": delivery.subject,
                "status": delivery.status,
                "error_code": delivery.error_code,
                "attempt_count": delivery.attempt_count,
                "created_at": delivery.created_at,
            })
        return no_store(Response({"notifications": rows}))


class AdminEnquiryExportView(APIView):
    permission_classes = [IsStaffAdmin]

    def get(self, request):
        qs = _apply_filters(_base_queryset(), request.query_params, include_contact_search=True)
        record_enquiry_access(
            actor=request.user,
            action=EnquiryAccessEvent.ACTION_EXPORT,
            details="platform export",
        )
        return no_store(Response({
            "filename": "enquiries.csv",
            "csv": _csv(qs.order_by("-created_at")[:2000], request.user),
        }))
