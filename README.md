# DeviseFlow — MVP de présentation

MVP du projet final Bachelor d'Obed Mboma, construit à partir du POC technique
validé (décision GO). Site web professionnel et couche SaaS de démonstration,
pour la présentation de fin d'année : société fictive présentée comme validée,
abonnements simulés, aucun paiement réel, aucune détention ni transfert de fonds,
taux indicatifs sourcés Banque centrale européenne via l'API Frankfurter
(gratuite, sans clé).

## Fonctionnalités

- **Site** : accueil avec convertisseur, fonctionnalités, tarifs de présentation,
  inscription, connexion, dashboard, responsive, accessibilité de base
  (lien d'évitement, labels, focus visible, rôles ARIA sur graphique et barres).
- **Cœur POC conservé** : 11 devises, taux croisés via EUR, calculs Decimal,
  historique graphique 30 jours, fallback cache base puis démonstration signalée.
- **SaaS de démonstration** : comptes et rôles (utilisateur/admin), alertes de
  seuil vérifiées au dashboard et journalisées avec e-mail simulé (console locale,
  aucun envoi réel par défaut), budgets voyage/projet avec avancement, factures
  et dépenses multi-devises rattachables à un budget, rapport imprimable et
  export CSV, abonnements simulés, page d'administration.
- **API REST** documentée sur `/api/` : `/api/devises/`, `/api/taux/`,
  `/api/convertir/?montant=100&source=EUR&cible=USD`,
  `/api/historique/?source=EUR&cible=USD`.

## Lancement local (SQLite)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo        # données de démonstration locales
python manage.py runserver
# http://127.0.0.1:8000/  — compte démo local : demo / demo-deviseflow
```

## Tests

```bash
python manage.py test   # 18 tests : POC + comptes, rôles, budgets, API, exports
```

## PostgreSQL (cible SaaS)

```bash
cp .env.example .env    # renseigner DATABASE_URL et DJANGO_SECRET_KEY
docker compose up       # Django + PostgreSQL 16
```

## Structure

- `converter/services.py` — cœur Data : API, cache BDD, fallback, conversion.
- `converter/models.py` — devises, taux, conversions, alertes, profils et rôles,
  budgets, factures, abonnements simulés, journal des notifications.
- `converter/views.py` — site, dashboard, SaaS de démonstration, admin, API.
- `converter/templates/converter/` — pages navy/orange, responsive.
- `converter/management/commands/seed_demo.py` — données de démonstration.
- `captures/` — captures desktop et mobile du rendu réel.
- `rapport-mvp-deviseflow.pdf` — rapport MVP : construit, limites, suite.

## Limites franches

Taux quotidiens BCE (pas de temps réel, pas de franc CFA), SQLite en local
(PostgreSQL configuré via docker-compose), e-mails d'alerte simulés et journalisés
sans SMTP, abonnements simulés sans prestataire de paiement, API sans clés ni
quotas. Ce sont les étapes de production, hors périmètre de la présentation.
