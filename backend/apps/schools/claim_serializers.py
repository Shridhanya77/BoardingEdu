from rest_framework import serializers

from apps.contact_validation import normalize_phone_number
from apps.turnstile import verify_turnstile
from apps.users.models import User

from .models import (
    SchoolClaimDocument,
    SchoolClaimRequest,
    SchoolClaimVerification,
    SchoolOwnership,
)


MAX_CLAIM_DOCUMENT_BYTES = 10 * 1024 * 1024
_FILE_SIGNATURES = {
    "pdf": (b"%PDF-", "application/pdf"),
    "jpg": (b"\xff\xd8\xff", "image/jpeg"),
    "jpeg": (b"\xff\xd8\xff", "image/jpeg"),
    "png": (b"\x89PNG\r\n\x1a\n", "image/png"),
}


def validate_claim_file(upload):
    extension = upload.name.rsplit(".", 1)[-1].lower() if "." in upload.name else ""
    signature = _FILE_SIGNATURES.get(extension)
    if upload.size <= 0 or upload.size > MAX_CLAIM_DOCUMENT_BYTES:
        raise serializers.ValidationError("Files must be between 1 byte and 10 MB.")
    if signature is None:
        raise serializers.ValidationError("Upload a PDF, JPG, JPEG, or PNG file.")
    header = upload.read(8)
    upload.seek(0)
    expected_signature, expected_type = signature
    if not header.startswith(expected_signature):
        raise serializers.ValidationError("The uploaded file content does not match its file type.")
    if upload.content_type and upload.content_type.lower() not in {
        expected_type,
        "application/octet-stream",
    }:
        raise serializers.ValidationError("The uploaded file content type is not supported.")
    return upload


class SchoolClaimCreateSerializer(serializers.Serializer):
    applicant_name = serializers.CharField(max_length=160)
    designation = serializers.ChoiceField(choices=SchoolClaimRequest.DESIGNATION_CHOICES)
    official_email = serializers.EmailField(max_length=254)
    mobile_number = serializers.CharField(max_length=17)
    relationship = serializers.CharField(max_length=200)
    explanation = serializers.CharField(max_length=3000, allow_blank=True, required=False)
    authorization_document = serializers.FileField(write_only=True)
    affiliation_document = serializers.FileField(write_only=True, required=False)

    def validate_applicant_name(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("Enter the applicant's full name.")
        return value

    def validate_official_email(self, value):
        return value.strip().lower()

    def validate_mobile_number(self, value):
        return normalize_phone_number(value)

    def validate_relationship(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Describe your relationship with the school.")
        return value

    def validate_authorization_document(self, value):
        return validate_claim_file(value)

    def validate_affiliation_document(self, value):
        return validate_claim_file(value)

    def validate(self, attrs):
        if not attrs.get("explanation"):
            attrs["explanation"] = ""
        return attrs


class SchoolClaimAccountCreateSerializer(serializers.Serializer):
    applicant_name = serializers.CharField(max_length=160)
    username = serializers.CharField(
        max_length=150,
        validators=User._meta.get_field("username").validators,
    )
    official_email = serializers.EmailField(max_length=254)
    mobile_number = serializers.CharField(max_length=17)
    password = serializers.CharField(write_only=True, min_length=8, max_length=128)
    password_confirm = serializers.CharField(write_only=True, min_length=8, max_length=128)

    def validate_applicant_name(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("Enter the applicant's full name.")
        return value

    def validate_username(self, value):
        value = value.strip()
        if not value or User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError(
                "That username cannot be used. Choose another or sign in to your claim account."
            )
        return value

    def validate_official_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "An account already uses this email. Sign in with that account to track your claim."
            )
        return value

    def validate_mobile_number(self, value):
        return normalize_phone_number(value)

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                {"password_confirm": "Passwords do not match."}
            )
        from django.contrib.auth.password_validation import validate_password
        from django.core.exceptions import ValidationError as DjangoValidationError

        try:
            validate_password(attrs["password"])
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": error.messages}) from error
        request = self.context.get("request")
        if request is not None:
            verify_turnstile(request)
        return attrs


class SchoolClaimDocumentSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=SchoolClaimDocument.KIND_CHOICES)
    file = serializers.FileField()

    def validate_file(self, value):
        return validate_claim_file(value)


class SchoolClaimStatusSerializer(serializers.ModelSerializer):
    school_id = serializers.UUIDField(source="school.school_id", read_only=True)
    school_name = serializers.CharField(source="school.school_name", read_only=True)
    designation_display = serializers.CharField(source="get_designation_display", read_only=True)
    email_verified = serializers.BooleanField(read_only=True)
    mobile_verified = serializers.BooleanField(read_only=True)
    documents = serializers.SerializerMethodField()
    history = serializers.SerializerMethodField()

    class Meta:
        model = SchoolClaimRequest
        fields = [
            "claim_id",
            "school_id",
            "school_name",
            "applicant_name",
            "designation",
            "designation_display",
            "official_email",
            "mobile_number",
            "relationship",
            "explanation",
            "status",
            "conflict_detected",
            "email_verified",
            "mobile_verified",
            "submitted_at",
            "documents",
            "history",
        ]
        read_only_fields = fields

    def get_documents(self, obj):
        return [
            {
                "document_id": str(document.document_id),
                "kind": document.kind,
                "kind_display": document.get_kind_display(),
                "original_name": document.original_name,
                "uploaded_at": document.uploaded_at,
            }
            for document in obj.documents.all()
        ]

    def get_history(self, obj):
        return [
            {
                "action": event.action,
                "status": event.new_status or event.previous_status,
                "note": "" if event.action in {"APPROVED", "REJECTED"} else event.note,
                "created_at": event.created_at,
            }
            for event in obj.audit_events.all()
            if not event.is_internal
            and event.action not in {"INTERNAL_NOTE", "OWNERSHIP_REVOKED"}
        ]


class SchoolOwnershipSerializer(serializers.ModelSerializer):
    school_name = serializers.CharField(source="school.school_name", read_only=True)
    user_email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = SchoolOwnership
        fields = ["ownership_id", "school_name", "user_email", "designation", "status", "approved_at"]
        read_only_fields = fields


class SchoolClaimVerificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = SchoolClaimVerification
        fields = ["method", "target", "status", "verified_at", "created_at"]
        read_only_fields = fields
