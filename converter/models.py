"""Modèles minimaux du POC : devises, taux horodatés, conversions, alertes."""
from django.db import models


class Devise(models.Model):
    code = models.CharField(max_length=3, primary_key=True)  # ex. EUR
    nom = models.CharField(max_length=80)
    symbole = models.CharField(max_length=8, blank=True)
    decimales = models.PositiveSmallIntegerField(default=2)

    def __str__(self):
        return f"{self.code} — {self.nom}"


class TauxChange(models.Model):
    """Un taux = valeur d'1 unité de `base` dans `devise`, à une date, sourcé."""
    base = models.ForeignKey(Devise, on_delete=models.CASCADE, related_name="taux_emis")
    devise = models.ForeignKey(Devise, on_delete=models.CASCADE, related_name="taux_recus")
    taux = models.DecimalField(max_digits=18, decimal_places=8)
    date_taux = models.DateField()
    source = models.CharField(max_length=80, default="Frankfurter (BCE)")
    recupere_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("base", "devise", "date_taux", "source")
        ordering = ["-date_taux"]

    def __str__(self):
        return f"1 {self.base_id} = {self.taux} {self.devise_id} ({self.date_taux})"


class Conversion(models.Model):
    montant = models.DecimalField(max_digits=16, decimal_places=2)
    devise_source = models.ForeignKey(Devise, on_delete=models.PROTECT, related_name="conversions_source")
    devise_cible = models.ForeignKey(Devise, on_delete=models.PROTECT, related_name="conversions_cible")
    taux_applique = models.DecimalField(max_digits=18, decimal_places=8)
    resultat = models.DecimalField(max_digits=18, decimal_places=2)
    date_taux = models.DateField()
    source = models.CharField(max_length=80)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cree_le"]


class Alerte(models.Model):
    devise_source = models.ForeignKey(Devise, on_delete=models.CASCADE, related_name="alertes_source")
    devise_cible = models.ForeignKey(Devise, on_delete=models.CASCADE, related_name="alertes_cible")
    seuil = models.DecimalField(max_digits=18, decimal_places=6)
    sens = models.CharField(max_length=4, choices=[("gte", "≥ seuil"), ("lte", "≤ seuil")], default="gte")
    active = models.BooleanField(default=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    def declenchee(self, taux_actuel):
        return taux_actuel >= self.seuil if self.sens == "gte" else taux_actuel <= self.seuil
