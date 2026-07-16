"""Forms for placing and updating orders."""

from django import forms

from apps.accounts.forms import BootstrapFormMixin
from apps.inventory.models import Product

from .models import Order


class OrderRequestForm(BootstrapFormMixin, forms.Form):
    """Form for staff to request inventory items."""

    product = forms.ModelChoiceField(
        queryset=Product.objects.filter(is_active=True).order_by("name"),
        empty_label="Select a product...",
    )
    quantity = forms.IntegerField(min_value=1, initial=1)
    notes = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Optional purpose or desk/team note"}),
    )

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._style_fields()
        self.fields["quantity"].widget.attrs.update({"inputmode": "numeric"})


class OrderStatusForm(BootstrapFormMixin, forms.Form):
    """Form for issuers and admins to update an order's status."""

    status = forms.ChoiceField(choices=Order.Status.choices)

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._style_fields()
