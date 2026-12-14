import mimetypes
from pathlib import Path

from django.db import transaction
from django.db.utils import IntegrityError
from django.conf import settings
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError

from apps.notifications.otp import OtpError, issue_otp
from apps.users.models import User
from apps.users.permissions import IsSuperAdmin

from .claim_serializers import (
    SchoolClaimAccountCreateSerializer,
    SchoolClaimCreateSerializer,
    SchoolClaimDocumentSerializer,
    SchoolClaimStatusSerializer,
)
from .claims import (
    ClaimDeliveryUnavailable,
    create_claim,
    issue_claim_code,
    revoke_ownership,
    transition_claim,
    verify_claim_code,
)
from .models import (
    School,
    SchoolClaimAuditEvent,
    SchoolClaimDocument,
    SchoolClaimRequest,
    SchoolClaimVerification,
    SchoolOwnership,
)


class SchoolClaimAvailabilityView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request, school_id):
        school = get_object_or_404(School.objects.filter(status=True), pk=school_id)
        claimed = SchoolOwnership.objects.filter(
            school=school,
            status__in=[
                SchoolOwnership.STATUS_ACTIVE,
                SchoolOwnership.STATUS_SUSPENDED,
            ],
        ).exists() or school.school_admin_profiles.exists()
        active_claim = (
            SchoolClaimRequest.objects.filter(
                school=school,
                status__in=[
                    SchoolClaimRequest.STATUS_PENDING,
                    SchoolClaimRequest.STATUS_NEEDS_INFO,
                ],
            )
            .order_by("-submitted_at")
            .values_list("status", flat=True)
            .first()
        )
        claim_status = (
            "VERIFIED"
            if claimed
            else "ADDITIONAL_INFORMATION_REQUIRED"
            if active_claim == SchoolClaimRequest.STATUS_NEEDS_INFO
            else "PENDING"
            if active_claim
            else "UNCLAIMED"
        )
        return Response(
            {
                "school_id": str(school.pk),
                "is_claimed": claimed,
                "claim_status": claim_status,
            }
        )


class SchoolClaimCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [JSONParser, FormParser, MultiPartParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "school_claim_submission"

    def post(self, request, school_id):
        school = get_object_or_404(School.objects.filter(status=True), pk=school_id)
        serializer = SchoolClaimCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        fields = {
            key: value
            for key, value in serializer.validated_data.items()
            if key not in {"authorization_document", "affiliation_document"}
        }
        documents = [
            (
                SchoolClaimDocument.KIND_AUTHORIZATION,
                serializer.validated_data["authorization_document"],
            )
        ]
        if serializer.validated_data.get("affiliation_document"):
            documents.append(
                (
                    SchoolClaimDocument.KIND_AFFILIATION,
                    serializer.validated_data["affiliation_document"],
                )
            )

        saved_documents = []
        try:
            with transaction.atomic():
                claim = create_claim(
                    school=school,
                    applicant=request.user,
                    validated_data=fields,
                )
                for kind, uploaded_file in documents:
                    document = SchoolClaimDocument.objects.create(
                        claim=claim,
                        kind=kind,
                        file=uploaded_file,
                        original_name=Path(uploaded_file.name).name[:255],
                        content_type=uploaded_file.content_type or mimetypes.guess_type(uploaded_file.name)[0] or "application/octet-stream",
                        size_bytes=uploaded_file.size,
                        uploaded_by=request.user,
                    )
                    saved_documents.append(document)
                    SchoolClaimAuditEvent.objects.create(
                        claim=claim,
                        actor=request.user,
                        action="DOCUMENT_UPLOADED",
                        note=f"{document.get_kind_display()} uploaded.",
                    )
        except Exception:
            for document in saved_documents:
                document.file.storage.delete(document.file.name)
            raise

        return Response(
            SchoolClaimStatusSerializer(claim).data,
            status=status.HTTP_201_CREATED,
        )


class SchoolClaimAccountCreateView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    parser_classes = [FormParser, MultiPartParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "school_claim_submission"

    def post(self, request, school_id):
        school = get_object_or_404(School.objects.filter(status=True), pk=school_id)
        serializer = SchoolClaimAccountCreateSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        validated = dict(serializer.validated_data)
        username = validated.pop("username")
        password = validated.pop("password")
        validated.pop("password_confirm")
        applicant_name = validated["applicant_name"]
        official_email = validated["official_email"]
        first_name, _, last_name = applicant_name.partition(" ")

        try:
            with transaction.atomic():
                applicant = User.objects.create_user(
                    username=username,
                    email=official_email,
                    first_name=first_name,
                    last_name=last_name,
                    phone=validated["mobile_number"],
                    password=password,
                    role=User.ROLE_SCHOOL_CLAIMANT,
                    is_email_verified=False,
                )
                issue_otp(
                    applicant,
                    "register",
                    client_ip=request.META.get("REMOTE_ADDR", ""),
                )
        except OtpError as error:
            raise ClaimDeliveryUnavailable() from error
        except IntegrityError as error:
            raise ValidationError(
                {"detail": "Unable to create a claim account with those details. Please check the username and email or sign in to your existing claim account."}
            ) from error

        return Response(
            {
                "detail": "Claim account created. Verify your email, then complete the claim application.",
                "otp_required": True,
                "purpose": "register",
                "email": applicant.email,
                "school_id": str(school.pk),
            },
            status=status.HTTP_201_CREATED,
        )


class MySchoolClaimsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        claims = (
            SchoolClaimRequest.objects.filter(applicant=request.user)
            .select_related("school")
            .prefetch_related("documents", "verifications", "audit_events")
        )
        return Response(SchoolClaimStatusSerializer(claims, many=True).data)


class SchoolClaimDocumentUploadView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [FormParser, MultiPartParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "school_claim_submission"

    def post(self, request, claim_id):
        claim = get_object_or_404(
            SchoolClaimRequest.objects.filter(applicant=request.user),
            pk=claim_id,
        )
        if claim.status not in {SchoolClaimRequest.STATUS_PENDING, SchoolClaimRequest.STATUS_NEEDS_INFO}:
            return Response({"detail": "Documents cannot be added to a resolved claim."}, status=400)
        serializer = SchoolClaimDocumentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        uploaded_file = serializer.validated_data["file"]
        with transaction.atomic():
            document = SchoolClaimDocument.objects.create(
                claim=claim,
                kind=serializer.validated_data["kind"],
                file=uploaded_file,
                original_name=Path(uploaded_file.name).name[:255],
                content_type=uploaded_file.content_type or mimetypes.guess_type(uploaded_file.name)[0] or "application/octet-stream",
                size_bytes=uploaded_file.size,
                uploaded_by=request.user,
            )
            previous_status = claim.status
            if previous_status == SchoolClaimRequest.STATUS_NEEDS_INFO:
                claim.status = SchoolClaimRequest.STATUS_PENDING
                claim.save(update_fields=["status", "updated_at"])
            SchoolClaimAuditEvent.objects.create(
                claim=claim,
                actor=request.user,
                action="DOCUMENT_UPLOADED",
                previous_status=previous_status,
                new_status=claim.status,
                note=f"{document.get_kind_display()} uploaded.",
            )
        return Response(
            {
                "document_id": str(document.document_id),
                "kind": document.kind,
                "original_name": document.original_name,
                "uploaded_at": document.uploaded_at,
            },
            status=status.HTTP_201_CREATED,
        )


class SchoolClaimEmailCodeView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "school_claim_otp"

    def post(self, request, claim_id):
        claim = get_object_or_404(
            SchoolClaimRequest.objects.filter(applicant=request.user),
            pk=claim_id,
        )
        if claim.status not in {SchoolClaimRequest.STATUS_PENDING, SchoolClaimRequest.STATUS_NEEDS_INFO}:
            return Response({"detail": "This claim is no longer awaiting verification."}, status=400)
        if claim.verifications.filter(
            method=SchoolClaimVerification.METHOD_EMAIL,
            status=SchoolClaimVerification.STATUS_VERIFIED,
        ).exists():
            return Response({"detail": "The official email is already verified."})
        issue_claim_code(
            claim=claim,
            method=SchoolClaimVerification.METHOD_EMAIL,
            target=claim.official_email,
        )
        return Response({"detail": "A verification code was sent to the official email address."})


class SchoolClaimMobileCodeView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "school_claim_otp"

    def post(self, request, claim_id):
        claim = get_object_or_404(
            SchoolClaimRequest.objects.filter(applicant=request.user),
            pk=claim_id,
        )
        if claim.status not in {SchoolClaimRequest.STATUS_PENDING, SchoolClaimRequest.STATUS_NEEDS_INFO}:
            return Response({"detail": "This claim is no longer awaiting verification."}, status=400)
        if not getattr(settings, "SMS_API_URL", "") or not getattr(settings, "SMS_API_KEY", ""):
            return Response({"detail": "Mobile verification is not configured."}, status=503)
        issue_claim_code(
            claim=claim,
            method=SchoolClaimVerification.METHOD_MOBILE,
            target=claim.mobile_number,
        )
        return Response({"detail": "A verification code was sent to the mobile number."})


class SchoolClaimCodeVerifyView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "school_claim_otp"

    def post(self, request, claim_id, method):
        claim = get_object_or_404(
            SchoolClaimRequest.objects.filter(applicant=request.user),
            pk=claim_id,
        )
        methods = {
            "email": SchoolClaimVerification.METHOD_EMAIL,
            "mobile": SchoolClaimVerification.METHOD_MOBILE,
        }
        verification_method = methods.get(method.lower())
        if verification_method is None:
            return Response({"detail": "Unsupported verification method."}, status=404)
        verification = verify_claim_code(
            claim=claim,
            method=verification_method,
            code=str(request.data.get("code") or ""),
        )
        return Response(
            {
                "detail": "Verification completed.",
                "method": verification.method,
                "verified_at": verification.verified_at,
            }
        )


class SchoolClaimReviewView(APIView):
    permission_classes = [IsSuperAdmin]

    def post(self, request, claim_id):
        action = str(request.data.get("action") or "").upper()
        note = str(request.data.get("note") or "").strip()
        if action not in {"APPROVE", "REJECT", "REQUEST_DOCUMENTS", "INTERNAL_NOTE"}:
            return Response(
                {"action": "Choose APPROVE, REJECT, REQUEST_DOCUMENTS, or INTERNAL_NOTE."},
                status=400,
            )
        if not note:
            return Response({"note": "A review note is required."}, status=400)
        claim = get_object_or_404(SchoolClaimRequest, pk=claim_id)
        transition_claim(claim_id=claim.pk, actor=request.user, action=action, note=note)
        return Response(SchoolClaimStatusSerializer(
            SchoolClaimRequest.objects.select_related("school").prefetch_related(
                "documents", "verifications", "audit_events"
            ).get(pk=claim.pk)
        ).data)


class SchoolOwnershipRevokeView(APIView):
    permission_classes = [IsSuperAdmin]

    def post(self, request, ownership_id):
        note = str(request.data.get("note") or "").strip()
        if not note:
            return Response({"note": "A revocation reason is required."}, status=400)
        ownership = get_object_or_404(SchoolOwnership, pk=ownership_id)
        revoke_ownership(ownership_id=ownership.pk, actor=request.user, note=note)
        return Response({"detail": "School administrator access was revoked."})


class SchoolOwnershipSuspendView(APIView):
    permission_classes = [IsSuperAdmin]

    def post(self, request, ownership_id):
        reason = str(request.data.get("reason") or "").strip()
        if not reason:
            return Response({"reason": "A suspension reason is required."}, status=400)
        ownership = get_object_or_404(SchoolOwnership, pk=ownership_id)
        from .claims import suspend_ownership

        suspend_ownership(
            ownership_id=ownership.pk,
            actor=request.user,
            reason=reason,
        )
        return Response({"detail": "School administrator access was suspended."})


class SchoolOwnershipReinstateView(APIView):
    permission_classes = [IsSuperAdmin]

    def post(self, request, ownership_id):
        note = str(request.data.get("note") or "").strip()
        ownership = get_object_or_404(SchoolOwnership, pk=ownership_id)
        from .claims import reinstate_ownership

        reinstate_ownership(
            ownership_id=ownership.pk,
            actor=request.user,
            note=note,
        )
        return Response({"detail": "School administrator access was reinstated."})


class SchoolClaimDocumentDownloadView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, claim_id, document_id):
        document = get_object_or_404(
            SchoolClaimDocument.objects.select_related("claim"),
            pk=document_id,
            claim_id=claim_id,
        )
        is_platform_admin = (
            request.user.is_superuser or request.user.role == User.ROLE_SUPER_ADMIN
        )
        if not is_platform_admin and document.claim.applicant_id != request.user.pk:
            return Response({"detail": "Not found."}, status=404)
        file_handle = document.file.open("rb")
        response = FileResponse(
            file_handle,
            as_attachment=True,
            filename=Path(document.original_name).name,
            content_type=document.content_type,
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response
