"""Données de démonstration locales pour la présentation.

Crée un compte démo, un budget, des factures/dépenses, une alerte et un
abonnement simulé. Idempotent : relançable sans doublon.
"""
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from converter.models import Abonnement, Alerte, Budget, Facture, Profil
from converter.services import assurer_devises


class Command(BaseCommand):
    help = "Crée les données de démonstration locales DeviseFlow."

    def handle(self, *args, **options):
        assurer_devises()
        user, cree = User.objects.get_or_create(
            username="demo", defaults={"email": "demo@deviseflow.example"})
        if cree:
            user.set_password("demo-deviseflow")
            user.save()
        Profil.objects.get_or_create(
            utilisateur=user,
            defaults={"entreprise": "Studio Démo — freelance design"})
        budget, _ = Budget.objects.get_or_create(
            utilisateur=user, nom="Voyage Lisbonne",
            defaults={"type_budget": "voyage", "devise_id": "USD",
                      "montant_cible": Decimal("1200")})
        Budget.objects.get_or_create(
            utilisateur=user, nom="Projet client international",
            defaults={"type_budget": "projet", "devise_id": "GBP",
                      "montant_cible": Decimal("3000")})
        pieces = [
            ("facture", "Facture client — identité visuelle", "1800", "USD",
             date(2026, 12, 10), "payee", None),
            ("depense", "Hôtel Lisbonne", "420", "USD",
             date(2026, 12, 18), "payee", budget),
            ("depense", "Vol Paris-Lisbonne", "260", "EUR",
             date(2026, 12, 15), "payee", budget),
            ("depense", "Logiciel design (abonnement)", "45", "USD",
             date(2026, 12, 20), "en_attente", None),
        ]
        for type_piece, libelle, montant, devise, jour, statut, b in pieces:
            Facture.objects.get_or_create(
                utilisateur=user, libelle=libelle,
                defaults={"type_piece": type_piece, "montant": Decimal(montant),
                          "devise_id": devise, "date_piece": jour,
                          "statut": statut, "budget": b})
        Alerte.objects.get_or_create(
            utilisateur=user, devise_source_id="EUR", devise_cible_id="USD",
            seuil=Decimal("1.05"), defaults={"sens": "gte"})
        Abonnement.objects.get_or_create(
            utilisateur=user, plan="pro", statut="simule",
            defaults={"prix_mensuel": Decimal("6.99")})
        profil = user.profil
        profil.plan = "pro"
        profil.save(update_fields=["plan"])
        self.stdout.write(self.style.SUCCESS(
            "Démo prête : compte demo / demo-deviseflow (local uniquement)."))
