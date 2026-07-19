"""Forms for creating and updating announcements."""

from django import forms

from apps.accounts.forms import BootstrapFormMixin

from .models import Announcement


class AnnouncementForm(BootstrapFormMixin, forms.ModelForm):
    """Form for editing the active notice board message."""

    class Meta:
        model = Announcement
        fields = ("title", "message", "priority", "is_active")
        widgets = {
            "message": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._style_fields()
