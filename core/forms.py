"""Shared form infrastructure: bilingual error messages, translated labels,
and a multi-file input widget.

Labels are stored as translation KEYS (e.g. "achievement_name") and rendered
by the templates with `{% trans field.label %}` — keeping the whole form UI
in the custom dictionary system rather than hardcoded Indonesian.
"""

from django import forms

from core.i18n import translate


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    """A file field that accepts several files in one input."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"multiple": True}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_clean = super().clean
        if not data:
            return []
        if isinstance(data, (list, tuple)):
            return [res for d in data if d and (res := single_clean(d, initial)) is not None]
        res = single_clean(data, initial)
        return [res] if res is not None else []


class TranslatedFormMixin:
    """Adds `lang`-aware translation for validation messages to any Form.

    Pass `lang=<code>` from the view; default is Indonesian, matching the
    default session language. Also translates choice display labels for
    select fields when matching translation keys exist.
    """

    CHOICE_PREFIXES = {
        "category": "cat_",
        "level": "level_",
        "prodi": "prodi_",
        "jenis": "type_",
        "status": "status_",
    }

    def __init__(self, *args, lang="id", **kwargs):
        self.lang = lang
        super().__init__(*args, **kwargs)
        self._translate_default_error_messages()
        self._translate_choice_fields()

    def t(self, key, **kwargs):
        return translate(key, self.lang, **kwargs)

    def _translate_default_error_messages(self):
        required = self.t("form_required")
        for field in self.fields.values():
            field.error_messages["required"] = required

    def _translate_choice_fields(self):
        """Translate select option display labels for known coded choice fields."""
        for field_name, prefix in self.CHOICE_PREFIXES.items():
            field = self.fields.get(field_name)
            if field is not None and hasattr(field, "choices"):
                new_choices = []
                for val, label in field.choices:
                    if val:
                        new_choices.append((val, self.t(f"{prefix}{val}")))
                    else:
                        new_choices.append((val, label))
                field.choices = new_choices
                if hasattr(field, "widget") and hasattr(field.widget, "choices"):
                    field.widget.choices = new_choices
