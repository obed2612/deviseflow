"""Vues du MVP DeviseFlow.

Site professionnel (accueil, fonctionnalités, tarifs de présentation),
comptes et dashboard, couche SaaS de démonstration (alertes journalisées,
budgets, factures/dépenses, rapports exportables, abonnements simulés),
administration et API REST simple. Le cœur de conversion du POC est conservé.
"""
import csv
import json
from decimal import Decimal, InvalidOperation
from functools import wraps

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.db.models import Count, Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import AlerteForm, BudgetForm, ConversionForm, FactureForm, InscriptionForm
from .models import (PRIX_PLANS, Abonnement, Alerte, Budget, Conversion, Facture,
                     NotificationAlerte, Profil)
from .services import convertir, historique, recuperer_taux, taux_croise

PLANS_PRESENTATION = [
    {"code": "gratuit", "nom": "Gratuit", "prix": "0 €",
     "details": ["Convertisseur et taux BCE", "Historique 30 jours",
                 "3 alertes de seuil", "1 budget"]},
    {"code": "pro", "nom": "Pro", "prix": "6,99 €/mois",
     "details": ["Alertes illimitées", "Budgets voyage et projet",
                 "Factures et dépenses multi-devises", "Rapports exportables"]},
    {"code": "business", "nom": "Business", "prix": "19,99 €/mois",
     "details": ["Tout Pro", "Plusieurs utilisateurs", "Rôles et administration",
                 "Support prioritaire"]},
    {"code": "api", "nom": "API", "prix": "dès 29 €/mois",
     "details": ["API REST taux et conversions", "Historique programmable",
                 "Clés d'accès et quotas"]},
]


def profil_de(user):
    profil, _ = Profil.objects.get_or_create(utilisateur=user)
    return profil


def admin_requis(vue):
    @wraps(vue)
    @login_required
    def enveloppe(request, *args, **kwargs):
        if not profil_de(request.user).est_admin:
            messages.error(request, "Accès réservé aux administrateurs.")
            return redirect("dashboard")
        return vue(request, *args, **kwargs)
    return enveloppe


def _contexte_convertisseur(request):
    """Cœur POC conservé : conversion, historique, taux du jour."""
    taux, meta = recuperer_taux()
    resultat = taux_applique = None
    source, cible = "EUR", "USD"
    form = ConversionForm(request.POST or None)
    if request.method == "POST" and "convertir" in request.POST and form.is_valid():
        d = form.cleaned_data
        source, cible = d["source"], d["cible"]
        resultat, taux_applique = convertir(d["montant"], source, cible, taux)
        Conversion.objects.create(
            utilisateur=request.user if request.user.is_authenticated else None,
            montant=d["montant"], devise_source_id=source, devise_cible_id=cible,
            taux_applique=taux_applique, resultat=resultat,
            date_taux=meta["date_taux"], source=meta["source"])
    else:
        source = request.GET.get("source", "EUR")
        cible = request.GET.get("cible", "USD")
        if source not in taux:
            source = "EUR"
        if cible not in taux:
            cible = "USD"
        form = ConversionForm(initial={"montant": Decimal("100"),
                                       "source": source, "cible": cible})
        resultat, taux_applique = convertir(Decimal("100"), source, cible, taux)
    points, histo_api = historique(source, cible)
    return {"form": form, "resultat": resultat, "taux_applique": taux_applique,
            "source": source, "cible": cible, "meta": meta,
            "taux_table": sorted((c, v) for c, v in taux.items() if c != "EUR"),
            "points_json": json.dumps(points), "histo_api": histo_api,
            "taux": taux}


def accueil(request):
    contexte = _contexte_convertisseur(request)
    contexte.pop("taux")
    contexte["plans"] = PLANS_PRESENTATION
    return render(request, "converter/accueil.html", contexte)


def fonctionnalites(request):
    return render(request, "converter/fonctionnalites.html")


def tarifs(request):
    return render(request, "converter/tarifs.html",
                  {"plans": PLANS_PRESENTATION})


def inscription(request):
    if request.method == "POST":
        form = InscriptionForm(request.POST)
        if form.is_valid():
            user = form.save()
            Profil.objects.create(
                utilisateur=user,
                entreprise=form.cleaned_data.get("entreprise", ""))
            login(request, user)
            messages.success(request, "Compte créé, bienvenue sur DeviseFlow.")
            return redirect("dashboard")
    else:
        form = InscriptionForm()
    return render(request, "converter/inscription.html", {"form": form})


def _etat_alertes(user, taux):
    etats = []
    for a in Alerte.objects.filter(utilisateur=user).order_by("-cree_le"):
        try:
            actuel = taux_croise(taux, a.devise_source_id, a.devise_cible_id)
        except ValueError:
            continue
        etats.append({"alerte": a, "actuel": actuel,
                      "declenchee": a.active and a.declenchee(actuel)})
    return etats


def _verifier_alertes(user, taux):
    """Journalise et « envoie » (console) un e-mail simulé par alerte déclenchée."""
    nouvelles = 0
    for etat in _etat_alertes(user, taux):
        if not etat["declenchee"]:
            continue
        a = etat["alerte"]
        deja = NotificationAlerte.objects.filter(
            alerte=a, cree_le__date=timezone.localdate()).exists()
        if deja:
            continue
        message = (f"Alerte DeviseFlow : 1 {a.devise_source_id} = "
                   f"{etat['actuel']:.6f} {a.devise_cible_id} "
                   f"({a.get_sens_display()} {a.seuil}). Taux indicatif.")
        NotificationAlerte.objects.create(alerte=a, utilisateur=user,
                                          message=message)
        if user.email:
            send_mail("Alerte de taux DeviseFlow (simulation)", message,
                      None, [user.email], fail_silently=True)
        nouvelles += 1
    return nouvelles


def _budgets_avec_avancement(user, taux):
    lignes = []
    for b in Budget.objects.filter(utilisateur=user):
        depense = Decimal("0")
        for f in b.factures.filter(type_piece="depense").exclude(statut="annulee"):
            try:
                depense += convertir(f.montant, f.devise_id, b.devise_id, taux)[0]
            except ValueError:
                pass
        pct = int(min(depense / b.montant_cible * 100, 100)) if b.montant_cible else 0
        lignes.append({"budget": b, "depense": depense,
                       "restant": b.montant_cible - depense, "pct": pct})
    return lignes


@login_required
def dashboard(request):
    contexte = _contexte_convertisseur(request)
    taux = contexte.pop("taux")
    _verifier_alertes(request.user, taux)
    contexte.update({
        "profil": profil_de(request.user),
        "conversions": Conversion.objects.filter(utilisateur=request.user)[:8],
        "alertes": _etat_alertes(request.user, taux)[:6],
        "alerte_form": AlerteForm(),
        "budgets": _budgets_avec_avancement(request.user, taux),
        "factures": Facture.objects.filter(utilisateur=request.user)[:8],
        "notifications": NotificationAlerte.objects.filter(
            utilisateur=request.user)[:6],
        "abonnement": Abonnement.objects.filter(
            utilisateur=request.user, statut="simule").first(),
        "nb_alertes": Alerte.objects.filter(utilisateur=request.user,
                                            active=True).count(),
    })
    return render(request, "converter/dashboard.html", contexte)


@login_required
@require_POST
def creer_alerte(request):
    form = AlerteForm(request.POST)
    if form.is_valid():
        d = form.cleaned_data
        Alerte.objects.create(utilisateur=request.user,
                              devise_source_id=d["source"],
                              devise_cible_id=d["cible"],
                              seuil=d["seuil"], sens=d["sens"])
        messages.success(request, "Alerte créée.")
    else:
        messages.error(request, "Alerte invalide, vérifiez le seuil.")
    return redirect("dashboard")


@login_required
@require_POST
def basculer_alerte(request, pk):
    alerte = get_object_or_404(Alerte, pk=pk, utilisateur=request.user)
    alerte.active = not alerte.active
    alerte.save(update_fields=["active"])
    return redirect("dashboard")


@login_required
def budgets(request):
    if request.method == "POST":
        form = BudgetForm(request.POST)
        if form.is_valid():
            budget = form.save(commit=False)
            budget.utilisateur = request.user
            budget.save()
            messages.success(request, "Budget créé.")
            return redirect("budgets")
    else:
        form = BudgetForm()
    taux, meta = recuperer_taux()
    return render(request, "converter/budgets.html", {
        "form": form, "lignes": _budgets_avec_avancement(request.user, taux),
        "meta": meta})


@login_required
def factures(request):
    if request.method == "POST":
        form = FactureForm(request.POST, utilisateur=request.user)
        if form.is_valid():
            facture = form.save(commit=False)
            facture.utilisateur = request.user
            facture.save()
            messages.success(request, "Pièce enregistrée.")
            return redirect("factures")
    else:
        form = FactureForm(utilisateur=request.user)
    taux, meta = recuperer_taux()
    lignes = []
    for f in Facture.objects.filter(utilisateur=request.user):
        try:
            eur = convertir(f.montant, f.devise_id, "EUR", taux)[0]
        except ValueError:
            eur = None
        lignes.append({"facture": f, "eur": eur})
    return render(request, "converter/factures.html",
                  {"form": form, "lignes": lignes, "meta": meta})


@login_required
def rapport(request):
    taux, meta = recuperer_taux()
    lignes = []
    total_depenses = total_factures = Decimal("0")
    for f in Facture.objects.filter(utilisateur=request.user).exclude(
            statut="annulee"):
        try:
            eur = convertir(f.montant, f.devise_id, "EUR", taux)[0]
        except ValueError:
            continue
        lignes.append({"facture": f, "eur": eur})
        if f.type_piece == "depense":
            total_depenses += eur
        else:
            total_factures += eur
    return render(request, "converter/rapport.html", {
        "lignes": lignes, "meta": meta, "total_depenses": total_depenses,
        "total_factures": total_factures,
        "solde": total_factures - total_depenses,
        "conversions": Conversion.objects.filter(utilisateur=request.user)[:20],
        "notifications": NotificationAlerte.objects.filter(
            utilisateur=request.user)[:10]})


@login_required
def rapport_csv(request):
    taux, meta = recuperer_taux()
    reponse = HttpResponse(content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = 'attachment; filename="rapport-deviseflow.csv"'
    writer = csv.writer(reponse, delimiter=";")
    writer.writerow(["Rapport DeviseFlow", "taux indicatifs", meta["source"],
                     str(meta["date_taux"])])
    writer.writerow(["Type", "Libellé", "Montant", "Devise", "Équivalent EUR",
                     "Date", "Statut", "Budget"])
    for f in Facture.objects.filter(utilisateur=request.user):
        try:
            eur = convertir(f.montant, f.devise_id, "EUR", taux)[0]
        except ValueError:
            eur = ""
        writer.writerow([f.get_type_piece_display(), f.libelle, f.montant,
                         f.devise_id, eur, f.date_piece,
                         f.get_statut_display(),
                         f.budget.nom if f.budget else ""])
    return reponse


@login_required
def abonnements(request):
    profil = profil_de(request.user)
    if request.method == "POST":
        plan = request.POST.get("plan", "")
        if plan in PRIX_PLANS:
            Abonnement.objects.filter(utilisateur=request.user,
                                      statut="simule").update(
                                          statut="annule", fin=timezone.now())
            Abonnement.objects.create(
                utilisateur=request.user, plan=plan,
                prix_mensuel=Decimal(PRIX_PLANS[plan]))
            profil.plan = plan
            profil.save(update_fields=["plan"])
            messages.success(
                request, f"Abonnement {plan} activé en simulation, "
                         "aucun paiement réel.")
            return redirect("abonnements")
    return render(request, "converter/abonnements.html", {
        "plans": PLANS_PRESENTATION, "profil": profil,
        "historique": Abonnement.objects.filter(utilisateur=request.user)[:10]})


@admin_requis
def administration(request):
    return render(request, "converter/administration.html", {
        "nb_utilisateurs": User.objects.count(),
        "nb_admins": Profil.objects.filter(role="admin").count(),
        "plans": Profil.objects.values("plan").annotate(n=Count("id")),
        "abonnements": Abonnement.objects.select_related("utilisateur")[:15],
        "notifications": NotificationAlerte.objects.select_related(
            "utilisateur")[:15],
        "totaux": Facture.objects.values("type_piece").annotate(
            n=Count("id"), total=Sum("montant")),
    })


# --- API REST simple, documentée sur /api/ ---

def api_doc(request):
    return render(request, "converter/api_doc.html")


def api_devises(request):
    from .services import DEVISES
    return JsonResponse({"devises": [
        {"code": c, "nom": n, "symbole": s} for c, n, s, _ in DEVISES]})


def api_taux(request):
    taux, meta = recuperer_taux()
    return JsonResponse({
        "base": "EUR", "source": meta["source"],
        "date_taux": str(meta["date_taux"]), "api_ok": meta["api_ok"],
        "demo": meta["demo"], "taux_indicatifs": True,
        "taux": {c: str(v) for c, v in sorted(taux.items())}})


def api_convertir(request):
    try:
        montant = Decimal(request.GET.get("montant", ""))
    except InvalidOperation:
        return JsonResponse({"erreur": "Paramètre montant invalide."}, status=400)
    source = request.GET.get("source", "EUR").upper()
    cible = request.GET.get("cible", "USD").upper()
    taux, meta = recuperer_taux()
    try:
        resultat, croise = convertir(montant, source, cible, taux)
    except ValueError as exc:
        return JsonResponse({"erreur": str(exc)}, status=400)
    return JsonResponse({
        "montant": str(montant), "source": source, "cible": cible,
        "resultat": str(resultat), "taux_applique": str(croise),
        "date_taux": str(meta["date_taux"]), "source_taux": meta["source"],
        "taux_indicatifs": True})


def api_historique(request):
    source = request.GET.get("source", "EUR").upper()
    cible = request.GET.get("cible", "USD").upper()
    points, via_api = historique(source, cible)
    return JsonResponse({"source": source, "cible": cible, "jours": 30,
                         "via_api": via_api,
                         "points": [{"date": d, "taux": v} for d, v in points]})
