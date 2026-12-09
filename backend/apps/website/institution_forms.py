from django import forms

from .models import InstitutionCategoryConfig
from .services import INSTITUTION_CATEGORY_TEXT_LIMITS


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