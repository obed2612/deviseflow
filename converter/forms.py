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


from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Budget, Facture


class InscriptionForm(UserCreationForm):
    email = forms.EmailField(label="E-mail")
    entreprise = forms.CharField(label="Entreprise / activité (optionnel)",
                                 required=False, max_length=120)

    class Meta:
        model = User
        fields = ["username", "email", "password1", "password2"]


class BudgetForm(forms.ModelForm):
    class Meta:
        model = Budget
        fields = ["nom", "type_budget", "devise", "montant_cible",
                  "date_debut", "date_fin"]
        widgets = {"date_debut": forms.DateInput(attrs={"type": "date"}),
                   "date_fin": forms.DateInput(attrs={"type": "date"})}


class FactureForm(forms.ModelForm):
    class Meta:
        model = Facture
        fields = ["type_piece", "libelle", "montant", "devise", "date_piece",
                  "statut", "budget"]
        widgets = {"date_piece": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, utilisateur=None, **kwargs):
        super().__init__(*args, **kwargs)
        if utilisateur is not None:
            self.fields["budget"].queryset = Budget.objects.filter(
                utilisateur=utilisateur)
