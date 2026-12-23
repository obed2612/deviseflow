"""Tests du POC : conversion, inversion, erreurs, fallback, persistance."""
import json
import urllib.error
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase

from . import services
from .forms import ConversionForm
from .models import Alerte, Conversion, TauxChange

REPONSE_API = json.dumps({"amount": 1.0, "base": "EUR", "date": "2026-12-22",
                          "rates": {"USD": 1.069, "GBP": 0.83609}}).encode()


class FausseReponse:
    def read(self): return REPONSE_API
    def __enter__(self): return self
    def __exit__(self, *a): return False


class ServicesTests(TestCase):
    def test_conversion_simple(self):
        taux = {"EUR": Decimal("1"), "USD": Decimal("1.069")}
        resultat, croise = services.convertir(Decimal("100"), "EUR", "USD", taux)
        self.assertEqual(resultat, Decimal("106.90"))
        self.assertEqual(croise, Decimal("1.069"))

    def test_inversion(self):
        taux = {"EUR": Decimal("1"), "USD": Decimal("1.069")}
        aller, _ = services.convertir(Decimal("100"), "EUR", "USD", taux)
        retour, _ = services.convertir(aller, "USD", "EUR", taux)
        self.assertAlmostEqual(float(retour), 100.0, places=1)

    def test_taux_croise_sans_eur(self):
        taux = {"EUR": Decimal("1"), "USD": Decimal("1.069"), "GBP": Decimal("0.83609")}
        croise = services.taux_croise(taux, "USD", "GBP")
        self.assertAlmostEqual(float(croise), 0.83609 / 1.069, places=6)

    def test_montant_invalide(self):
        with self.assertRaises(ValueError):
            services.convertir(Decimal("0"), "EUR", "USD", {"EUR": Decimal(1), "USD": Decimal(1)})
        with self.assertRaises(ValueError):
            services.convertir(Decimal("-5"), "EUR", "USD", {"EUR": Decimal(1), "USD": Decimal(1)})

    def test_formulaire_refuse_montant_negatif(self):
        form = ConversionForm(data={"montant": "-10", "source": "EUR", "cible": "USD"})
        self.assertFalse(form.is_valid())

    @patch("converter.services.urllib.request.urlopen", return_value=FausseReponse())
    def test_recuperation_api_et_persistance(self, _mock):
        taux, meta = services.recuperer_taux()
        self.assertTrue(meta["api_ok"])
        self.assertEqual(taux["USD"], Decimal("1.069"))
        self.assertTrue(TauxChange.objects.filter(devise_id="USD").exists())

    @patch("converter.services.urllib.request.urlopen",
           side_effect=urllib.error.URLError("hors ligne"))
    def test_fallback_cache_base(self, _mock):
        services.assurer_devises()
        from datetime import date
        TauxChange.objects.create(base_id="EUR", devise_id="USD",
                                  taux=Decimal("1.05"), date_taux=date(2026, 12, 20))
        taux, meta = services.recuperer_taux()
        self.assertFalse(meta["api_ok"])
        self.assertFalse(meta["demo"])
        self.assertEqual(taux["USD"], Decimal("1.05"))

    @patch("converter.services.urllib.request.urlopen",
           side_effect=urllib.error.URLError("hors ligne"))
    def test_fallback_demo_base_vide(self, _mock):
        taux, meta = services.recuperer_taux()
        self.assertTrue(meta["demo"])
        self.assertIn("USD", taux)


class VueTests(TestCase):
    @patch("converter.services.urllib.request.urlopen", return_value=FausseReponse())
    def test_page_et_conversion_persistee(self, _mock):
        reponse = self.client.post("/", {"montant": "100", "source": "EUR",
                                         "cible": "USD", "convertir": "1"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "106,90")
        self.assertEqual(Conversion.objects.count(), 1)

    def test_alerte_declenchee(self):
        services.assurer_devises()
        a = Alerte.objects.create(devise_source_id="EUR", devise_cible_id="USD",
                                  seuil=Decimal("1.05"), sens="gte")
        self.assertTrue(a.declenchee(Decimal("1.069")))
        self.assertFalse(a.declenchee(Decimal("1.01")))



class MvpTests(TestCase):
    """Couche SaaS de démonstration : comptes, rôles, budgets, API, exports."""

    def setUp(self):
        from django.contrib.auth.models import User
        services.assurer_devises()
        self.user = User.objects.create_user(
            "demo", email="demo@example.com", password="motdepasse-demo-123")
        from .models import Profil
        Profil.objects.create(utilisateur=self.user, entreprise="Studio Démo")

    def test_pages_publiques(self):
        for url in ["/fonctionnalites/", "/tarifs/", "/api/",
                    "/inscription/", "/connexion/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_dashboard_exige_connexion(self):
        reponse = self.client.get("/dashboard/")
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/connexion/", reponse.url)

    def test_inscription_cree_profil(self):
        reponse = self.client.post("/inscription/", {
            "username": "nouvelle", "email": "n@example.com",
            "entreprise": "Freelance",
            "password1": "motdepasse-solide-456",
            "password2": "motdepasse-solide-456"})
        self.assertEqual(reponse.status_code, 302)
        from django.contrib.auth.models import User
        self.assertTrue(User.objects.get(username="nouvelle").profil)

    @patch("converter.services.urllib.request.urlopen", return_value=FausseReponse())
    def test_dashboard_alerte_journalisee(self, _mock):
        from .models import NotificationAlerte
        Alerte.objects.create(utilisateur=self.user, devise_source_id="EUR",
                              devise_cible_id="USD", seuil=Decimal("1.05"),
                              sens="gte")
        self.client.force_login(self.user)
        reponse = self.client.get("/dashboard/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "déclenchée")
        self.assertEqual(NotificationAlerte.objects.count(), 1)
        # Deuxième visite le même jour : pas de doublon de notification.
        self.client.get("/dashboard/")
        self.assertEqual(NotificationAlerte.objects.count(), 1)

    def test_budget_facture_rapport_csv(self):
        from datetime import date
        from .models import Budget, Facture
        budget = Budget.objects.create(
            utilisateur=self.user, nom="Voyage Lisbonne", type_budget="voyage",
            devise_id="USD", montant_cible=Decimal("1000"))
        Facture.objects.create(
            utilisateur=self.user, budget=budget, type_piece="depense",
            libelle="Hôtel", montant=Decimal("200"), devise_id="USD",
            date_piece=date(2026, 12, 20), statut="payee")
        self.client.force_login(self.user)
        with patch("converter.services.urllib.request.urlopen",
                   return_value=FausseReponse()):
            self.assertContains(self.client.get("/budgets/"), "Voyage Lisbonne")
            self.assertContains(self.client.get("/factures/"), "Hôtel")
            self.assertContains(self.client.get("/rapport/"), "Rapport")
            csv_reponse = self.client.get("/rapport.csv")
        self.assertEqual(csv_reponse.status_code, 200)
        self.assertIn("Hôtel", csv_reponse.content.decode())

    def test_abonnement_simule_sans_paiement(self):
        from .models import Abonnement
        self.client.force_login(self.user)
        self.client.post("/abonnements/", {"plan": "pro"})
        abo = Abonnement.objects.get(utilisateur=self.user)
        self.assertEqual(abo.statut, "simule")
        self.user.refresh_from_db()
        self.assertEqual(self.user.profil.plan, "pro")

    def test_administration_reservee_admin(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/administration/").status_code, 302)
        self.user.profil.role = "admin"
        self.user.profil.save()
        self.assertEqual(self.client.get("/administration/").status_code, 200)

    @patch("converter.services.urllib.request.urlopen", return_value=FausseReponse())
    def test_api(self, _mock):
        taux = self.client.get("/api/taux/").json()
        self.assertEqual(taux["taux"]["USD"], "1.069")
        conv = self.client.get(
            "/api/convertir/?montant=100&source=EUR&cible=USD").json()
        self.assertEqual(conv["resultat"], "106.90")
        self.assertTrue(conv["taux_indicatifs"])
        self.assertEqual(
            self.client.get("/api/convertir/?montant=abc").status_code, 400)
        devises = self.client.get("/api/devises/").json()["devises"]
        self.assertEqual(len(devises), 11)
