from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("fonctionnalites/", views.fonctionnalites, name="fonctionnalites"),
    path("tarifs/", views.tarifs, name="tarifs"),
    path("inscription/", views.inscription, name="inscription"),
    path("connexion/", auth_views.LoginView.as_view(
        template_name="converter/connexion.html"), name="connexion"),
    path("deconnexion/", auth_views.LogoutView.as_view(), name="deconnexion"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("alertes/creer/", views.creer_alerte, name="creer_alerte"),
    path("alertes/<int:pk>/basculer/", views.basculer_alerte,
         name="basculer_alerte"),
    path("budgets/", views.budgets, name="budgets"),
    path("factures/", views.factures, name="factures"),
    path("rapport/", views.rapport, name="rapport"),
    path("rapport.csv", views.rapport_csv, name="rapport_csv"),
    path("abonnements/", views.abonnements, name="abonnements"),
    path("administration/", views.administration, name="administration"),
    path("api/", views.api_doc, name="api_doc"),
    path("api/devises/", views.api_devises, name="api_devises"),
    path("api/taux/", views.api_taux, name="api_taux"),
    path("api/convertir/", views.api_convertir, name="api_convertir"),
    path("api/historique/", views.api_historique, name="api_historique"),
]
