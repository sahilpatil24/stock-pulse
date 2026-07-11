"""Forms for managing inventory products and stock adjustments."""

from django import forms

from apps.accounts.forms import BootstrapFormMixin

from .models import Product


class ProductForm(BootstrapFormMixin, forms.ModelForm):
    """Create or update an inventory product."""

    class Meta:
        model = Product
        fields = ("name", "model_no", "category", "quantity", "low_stock_threshold", "description")
        widgets = {
            "description": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._style_fields()
        self.fields["name"].widget.attrs.setdefault("placeholder", "e.g. ThinkPad T14")
        self.fields["model_no"].widget.attrs.setdefault("placeholder", "e.g. LEN-T14-G4")

    def clean_model_no(self) -> str:
        model_no = self.cleaned_data["model_no"].strip()
        qs = Product.objects.filter(model_no__iexact=model_no)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("A product with this model number already exists.")
        return model_no


class StockAdjustmentForm(BootstrapFormMixin, forms.Form):
    """Form for recording an explicit restock or manual stock adjustment."""

    ADJUSTMENT_TYPES = (
        ("restock", "Add Stock (Restock)"),
        ("deduct", "Remove Stock (Correction)"),
    )

    adjustment_type = forms.ChoiceField(choices=ADJUSTMENT_TYPES)
    quantity = forms.IntegerField(min_value=1)
    note = forms.CharField(max_length=255, required=False)

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._style_fields()
        self.fields["note"].widget.attrs.setdefault("placeholder", "Optional reason or PO reference")
