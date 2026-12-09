from django import forms

from .models import InstitutionSEOOverride


class InstitutionSEOOverrideAdminForm(forms.ModelForm):
    profile_slug = forms.SlugField(
        max_length=300,
        required=True,
        label="School profile slug",
        help_text="Lowercase URL segment for this school (letters, numbers, hyphens). Saving updates the live profile URL and creates a redirect from the old URL.",
    )

    class Meta:
        model = InstitutionSEOOverride
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and getattr(self.instance, "school_id", None):
            self.fields["profile_slug"].initial = self.instance.school.slug

    def clean_profile_slug(self):
        from apps.schools.utils import unique_school_slug

        value = (self.cleaned_data.get("profile_slug") or "").strip()
        if not value:
            raise forms.ValidationError("Enter a profile slug.")
        school_id = self.instance.school_id if self.instance else None
        return unique_school_slug(value, school_id)

    def save(self, commit=True):
        override = super().save(commit=False)
        profile_slug = self.cleaned_data.get("profile_slug")
        if commit:
            override.save()
            if profile_slug and override.school.slug != profile_slug:
                school = override.school
                school.slug = profile_slug
                school.save(update_fields=["slug"])
        return override