"""Modèles du MVP : cœur POC (devises, taux, conversions, alertes) + couche SaaS
de démonstration (profils et rôles, budgets, factures/dépenses, abonnements
simulés, journal des notifications d'alerte)."""
from django.conf import settings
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
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="conversions")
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
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.CASCADE, related_name="alertes")
    devise_source = models.ForeignKey(Devise, on_delete=models.CASCADE, related_name="alertes_source")
    devise_cible = models.ForeignKey(Devise, on_delete=models.CASCADE, related_name="alertes_cible")
    seuil = models.DecimalField(max_digits=18, decimal_places=6)
    sens = models.CharField(max_length=4, choices=[("gte", "≥ seuil"), ("lte", "≤ seuil")], default="gte")
    active = models.BooleanField(default=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    def declenchee(self, taux_actuel):
        return taux_actuel >= self.seuil if self.sens == "gte" else taux_actuel <= self.seuil


PLANS = [("gratuit", "Gratuit"), ("pro", "Pro"), ("business", "Business"),
         ("api", "API")]
PRIX_PLANS = {"gratuit": "0", "pro": "6.99", "business": "19.99", "api": "29"}


class Profil(models.Model):
    """Profil SaaS rattaché au compte Django : rôle et plan courant."""
    utilisateur = models.OneToOneField(settings.AUTH_USER_MODEL,
                                       on_delete=models.CASCADE,
                                       related_name="profil")
    role = models.CharField(max_length=12, default="utilisateur",
                            choices=[("utilisateur", "Utilisateur"),
                                     ("admin", "Administrateur")])
    plan = models.CharField(max_length=12, default="gratuit", choices=PLANS)
    entreprise = models.CharField(max_length=120, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    @property
    def est_admin(self):
        return self.role == "admin" or self.utilisateur.is_staff

    def __str__(self):
        return f"{self.utilisateur.username} ({self.role}, {self.plan})"


class Budget(models.Model):
    """Budget voyage ou projet, suivi en devise cible."""
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL,
                                    on_delete=models.CASCADE, related_name="budgets")
    nom = models.CharField(max_length=120)
    type_budget = models.CharField(max_length=12, default="voyage",
                                   choices=[("voyage", "Voyage"),
                                            ("projet", "Projet")])
    devise = models.ForeignKey(Devise, on_delete=models.PROTECT,
                               related_name="budgets")
    montant_cible = models.DecimalField(max_digits=16, decimal_places=2)
    date_debut = models.DateField(null=True, blank=True)
    date_fin = models.DateField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cree_le"]

    def __str__(self):
        return f"{self.nom} — {self.montant_cible} {self.devise_id}"


class Facture(models.Model):
    """Facture émise ou dépense engagée, multi-devises, rattachable à un budget."""
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL,
                                    on_delete=models.CASCADE, related_name="factures")
    budget = models.ForeignKey(Budget, null=True, blank=True,
                               on_delete=models.SET_NULL, related_name="factures")
    type_piece = models.CharField(max_length=12, default="depense",
                                  choices=[("facture", "Facture"),
                                           ("depense", "Dépense")])
    libelle = models.CharField(max_length=160)
    montant = models.DecimalField(max_digits=16, decimal_places=2)
    devise = models.ForeignKey(Devise, on_delete=models.PROTECT,
                               related_name="factures")
    date_piece = models.DateField()
    statut = models.CharField(max_length=12, default="en_attente",
                              choices=[("en_attente", "En attente"),
                                       ("payee", "Payée"),
                                       ("annulee", "Annulée")])
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date_piece", "-cree_le"]

    def __str__(self):
        return f"{self.libelle} — {self.montant} {self.devise_id}"


class Abonnement(models.Model):
    """Abonnement SIMULÉ pour la présentation : aucun paiement réel."""
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL,
                                    on_delete=models.CASCADE,
                                    related_name="abonnements")
    plan = models.CharField(max_length=12, choices=PLANS)
    prix_mensuel = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    statut = models.CharField(max_length=12, default="simule",
                              choices=[("simule", "Simulé (présentation)"),
                                       ("annule", "Annulé")])
    debut = models.DateTimeField(auto_now_add=True)
    fin = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-debut"]


class NotificationAlerte(models.Model):
    """Journal des alertes déclenchées : e-mail simulé, aucun envoi réel par défaut."""
    alerte = models.ForeignKey(Alerte, on_delete=models.CASCADE,
                               related_name="notifications")
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL,
                                    related_name="notifications")
    message = models.CharField(max_length=300)
    canal = models.CharField(max_length=24, default="email_simule")
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cree_le"]
