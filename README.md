# DeviseFlow — POC technique

Projet final de Bachelor (ESTIAM) : transformer un convertisseur monétaire en SaaS de conversion et de suivi multi-devises.

Ce POC Django prouve la faisabilité technique : taux réels Frankfurter / Banque centrale européenne, 11 devises, historique 30 jours, alertes de seuil, fallback sur dernier taux connu, 10 tests automatisés verts. Décision : GO pour le MVP.

## Technologies
Python, Django, PostgreSQL (SQLite en local), Docker, API Frankfurter.

## Lancer en local
```bash
cp .env.example .env   # renseigner DJANGO_SECRET_KEY
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```
Ou `docker compose up`.

## Documents
- Rapport du POC : `docs/rapport-poc-deviseflow.pdf`
- Captures : `captures/`

Niveau honnête : POC académique, taux quotidiens indicatifs, pas encore d'authentification ni d'abonnements (couche SaaS du MVP).

---
Projet d'Obed Mboma — Bachelor 3 Développeur Data App & Design (ESTIAM), en recherche d'alternance Data / IA / DevOps en Île-de-France.
Portfolio : https://obed2612.github.io/portfolio/
