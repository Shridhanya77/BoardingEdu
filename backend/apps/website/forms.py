from django import forms

from .models import ManagedText
from .widgets import CharLimitedInput, CharLimitedTextarea


class ManagedTextAdminForm(forms.ModelForm):
    class Meta:
        model = ManagedText
        fields = ("label", "group", "key", "field_type", "default_value", "value", "status")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        limit = self.instance.max_characters if self.instance and self.instance.pk else 80
        field_type = getattr(self.instance, "field_type", ManagedText.TYPE_TEXT)
        if field_type == ManagedText.TYPE_COLOR:
            self.fields["value"].widget = CharLimitedInput(max_characters=limit, field_type="COLOR")
        elif limit > 120:
            self.fields["value"].widget = CharLimitedTextarea(max_characters=limit, attrs={"rows": 3})
        else:
            self.fields["value"].widget = CharLimitedInput(max_characters=limit, field_type="TEXT")
        self.fields["value"].help_text = (
            f"Override only. Maximum {limit} characters. Leave blank to use the original default."
        )