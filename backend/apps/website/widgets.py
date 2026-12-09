from django import forms


class CharLimitedInput(forms.TextInput):
    template_name = "website/widgets/char_limited_input.html"

    def __init__(self, *, max_characters: int, field_type: str = "TEXT", attrs=None):
        self.max_characters = max_characters
        self.field_type = field_type
        default_attrs = {"maxlength": str(max_characters), "data-char-limit": str(max_characters)}
        if field_type == "COLOR":
            default_attrs["type"] = "color"
        super().__init__(attrs={**(attrs or {}), **default_attrs})

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context["widget"]["max_characters"] = self.max_characters
        context["widget"]["field_type"] = self.field_type
        used = len(str(value or "").strip())
        remaining = max(self.max_characters - used, 0)
        context["widget"]["counter"] = f"{used} / {self.max_characters}"
        context["widget"]["remaining"] = remaining
        return context


class CharLimitedTextarea(forms.Textarea):
    template_name = "website/widgets/char_limited_textarea.html"

    def __init__(self, *, max_characters: int, attrs=None):
        self.max_characters = max_characters
        super().__init__(attrs={**(attrs or {}), "maxlength": str(max_characters), "data-char-limit": str(max_characters)})

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context["widget"]["max_characters"] = self.max_characters
        used = len(str(value or "").strip())
        remaining = max(self.max_characters - used, 0)
        context["widget"]["counter"] = f"{used} / {self.max_characters}"
        context["widget"]["remaining"] = remaining
        return context