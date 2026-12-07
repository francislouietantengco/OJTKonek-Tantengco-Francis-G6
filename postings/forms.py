from datetime import timedelta

from django import forms
from django.utils import timezone

from accounts.forms import StyledFormMixin

from .models import Field, OjtPosting


class PostingForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = OjtPosting
        fields = (
            "title", "field", "location", "duration_weeks", "slots",
            "application_deadline", "description", "requirements",
        )
        labels = {
            "duration_weeks": "Duration (weeks)",
            "application_deadline": "Application deadline",
            "requirements": "Skills / requirements",
        }
        help_texts = {
            "duration_weeks": "Between 4 and 24 weeks.",
            "slots": "How many students you will accept.",
        }
        widgets = {
            "application_deadline": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "description": forms.Textarea(attrs={"rows": 5}),
            "requirements": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.company = company or getattr(self.instance, "company", None)
        self.fields["field"].empty_label = "Select a field"
        self.fields["duration_weeks"].widget.attrs.update(min=OjtPosting.MIN_WEEKS, max=OjtPosting.MAX_WEEKS)
        self.fields["slots"].widget.attrs.update(min=1)
        # BR-17: field and duration are locked once the posting has received its first application.
        self.locked = bool(self.instance.pk and self.instance.applications.exists())
        if self.locked:
            for name in ("field", "duration_weeks"):
                self.fields[name].disabled = True
                self.fields[name].help_text = "Locked because this posting already has applications."

    def clean_slots(self):
        slots = self.cleaned_data["slots"]
        if self.instance.pk:
            accepted = self.instance.applications.filter(status="accepted").count()
            if slots < accepted:
                raise forms.ValidationError(f"You already accepted {accepted} student(s); slots cannot be lower.")
        return slots

    MAX_DEADLINE_DAYS = 365

    @staticmethod
    def _min_length(value, length, label):
        value = (value or "").strip()
        if len(value) < length:
            raise forms.ValidationError(f"{label} must be at least {length} characters.")
        return value

    def clean_title(self):
        return self._min_length(self.cleaned_data["title"], 3, "Title")

    def clean_location(self):
        return self._min_length(self.cleaned_data["location"], 2, "Location")

    def clean_description(self):
        return self._min_length(self.cleaned_data["description"], 10, "Description")

    def clean_requirements(self):
        return (self.cleaned_data.get("requirements") or "").strip() or None

    def clean_application_deadline(self):
        deadline = self.cleaned_data["application_deadline"]
        today = timezone.localdate()
        # BR-14 for new postings; for edits, compare with the original posting date.
        start = timezone.localdate(self.instance.created_at) if self.instance.pk else today
        if deadline < start:
            raise forms.ValidationError("The deadline cannot be earlier than the posting date.")
        # No past dates: new postings, and edits that move the deadline, must use today or later.
        changed = not self.instance.pk or deadline != self.instance.application_deadline
        if changed and deadline < today:
            raise forms.ValidationError("The deadline cannot be in the past.")
        if deadline > today + timedelta(days=self.MAX_DEADLINE_DAYS):
            raise forms.ValidationError("The deadline must be within one year from today.")
        return deadline

    def save(self, commit=True):
        posting = super().save(commit=False)
        if self.company is not None:
            posting.company = self.company
        if commit:
            posting.save()
        return posting


class PostingSearchForm(forms.Form):
    """F-06: search and filter by keyword, field, location and duration."""

    DURATION_CHOICES = [
        ("", "Any duration"),
        ("4-8", "4–8 weeks"),
        ("9-12", "9–12 weeks"),
        ("13-24", "13–24 weeks"),
    ]

    q = forms.CharField(required=False, max_length=100, widget=forms.TextInput(attrs={"placeholder": "Keyword, title or company"}))
    field = forms.ModelChoiceField(queryset=Field.objects.all(), required=False, empty_label="All fields")
    location = forms.CharField(required=False, max_length=100, widget=forms.TextInput(attrs={"placeholder": "City or area"}))
    duration = forms.ChoiceField(choices=DURATION_CHOICES, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            f.widget.attrs.setdefault("class", "input")
