from django import forms
from rest_framework.exceptions import ValidationError as DRFValidationError

from .models import InstitutionCategoryConfig
from .services import (
    INSTITUTION_CATEGORY_TEXT_LIMITS,
    validate_category_profile_pattern,
    validate_institution_category_text,
    validate_listing_slug,
)


class InstitutionCategoryAdminForm(forms.ModelForm):
    class Meta:
        model = InstitutionCategoryConfig
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        limit = INSTITUTION_CATEGORY_TEXT_LIMITS.get("contact_call_label", 40)
        self.fields["contact_call_label"].widget = forms.TextInput(
            attrs={"maxlength": str(limit), "data-char-limit": str(limit)},
        )
        self.fields["contact_call_label"].help_text = (
            f"Max {limit} characters. Shown as “{{label}}: phone” in the floating contact strip."
        )
        self.fields["listing_slug"].widget = forms.TextInput(
            attrs={"maxlength": "48", "placeholder": "e.g. boarding-schools or schools"},
        )
        self.fields["listing_slug"].help_text = (
            "Final URL segment for this category on directory and place listings. Max 48 characters."
        )
        self.fields["profile_url_pattern"].widget = forms.TextInput(
            attrs={
                "maxlength": "500",
                "placeholder": "/{category}/{country}/{state}/{city}/{slug}/",
            },
        )
        self.fields["profile_url_pattern"].help_text = (
            "Optional profile URL for this category. Required placeholders: "
            "{country}, {state}, {city}, and {slug}. Use {category} for this category's listing slug."
        )

    def clean(self):
        cleaned_data = super().clean()
        if "listing_slug" in cleaned_data:
            try:
                cleaned_data["listing_slug"] = validate_listing_slug(
                    cleaned_data["listing_slug"],
                    self.instance.category_key,
                )
            except DRFValidationError as error:
                self.add_error("listing_slug", str(error.detail))

        pattern = cleaned_data.get("profile_url_pattern")
        if pattern:
            try:
                cleaned_data["profile_url_pattern"] = validate_category_profile_pattern(
                    pattern,
                    category_key=self.instance.category_key,
                    listing_slug=cleaned_data.get("listing_slug") or self.instance.listing_slug,
                    exclude_id=self.instance.pk,
                )
            except DRFValidationError as error:
                self.add_error("profile_url_pattern", str(error.detail))

        for field in INSTITUTION_CATEGORY_TEXT_LIMITS:
            if field not in cleaned_data:
                continue
            try:
                cleaned_data[field] = validate_institution_category_text(
                    field,
                    cleaned_data[field],
                )
            except DRFValidationError as error:
                self.add_error(field, str(error.detail))
        return cleaned_data
