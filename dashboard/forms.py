"""Forms for admin achievement report filtering."""

from django import forms

from core.constants import ACHIEVEMENT_STATUS_CHOICES, PRODI_CHOICES
from core.forms import TranslatedFormMixin


class ReportFilterForm(TranslatedFormMixin, forms.Form):
    prodi = forms.ChoiceField(
        required=False,
        label="report_by_prodi",
        choices=[("", "---------")] + list(PRODI_CHOICES),
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )
    status = forms.ChoiceField(
        required=False,
        label="report_status_filter",
        choices=[("", "---------")] + list(ACHIEVEMENT_STATUS_CHOICES),
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )
    date_from = forms.DateField(
        required=False,
        label="report_date_from",
        widget=forms.DateInput(attrs={"class": "form-control form-control-sm", "type": "date"}),
    )
    date_to = forms.DateField(
        required=False,
        label="report_date_to",
        widget=forms.DateInput(attrs={"class": "form-control form-control-sm", "type": "date"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        all_label = self.t("filter_all")
        for fname in ("prodi", "status"):
            choices = list(self.fields[fname].choices)
            if choices and choices[0][0] == "":
                choices[0] = ("", all_label)
                self.fields[fname].choices = choices
                self.fields[fname].widget.choices = choices

    def clean(self):
        cleaned = super().clean()
        d_from = cleaned.get("date_from")
        d_to = cleaned.get("date_to")
        if d_from and d_to and d_to < d_from:
            self.add_error("date_to", self.t("err_date_range_invalid"))
        return cleaned
