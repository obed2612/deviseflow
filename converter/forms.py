from decimal import Decimal

from django import forms

from .services import DEVISES

CHOIX = [(c, f"{c} — {n}") for c, n, *_ in DEVISES]


class ConversionForm(forms.Form):
    montant = forms.DecimalField(min_value=Decimal("0.01"), max_digits=16,
                                 decimal_places=2, label="Montant")
    source = forms.ChoiceField(choices=CHOIX, initial="EUR", label="De")
    cible = forms.ChoiceField(choices=CHOIX, initial="USD", label="Vers")


class AlerteForm(forms.Form):
    source = forms.ChoiceField(choices=CHOIX, initial="EUR", label="De")
    cible = forms.ChoiceField(choices=CHOIX, initial="USD", label="Vers")
    seuil = forms.DecimalField(min_value=Decimal("0.000001"), max_digits=18,
                               decimal_places=6, label="Seuil")
    sens = forms.ChoiceField(choices=[("gte", "≥ seuil"), ("lte", "≤ seuil")], label="Sens")
