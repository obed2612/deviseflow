"""Cœur Data du POC : récupération des taux, cache BDD, fallback, conversion.

Source : API Frankfurter (taux de référence de la Banque centrale européenne),
gratuite et sans clé. Si l'API est indisponible, on sert le dernier taux connu
en base ; si la base est vide, un jeu de démonstration clairement signalé.
"""
import json
import urllib.error
import urllib.request
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.utils import timezone

from .models import Devise, TauxChange

DEVISES = [
    ("EUR", "Euro", "€", 2), ("USD", "Dollar américain", "$", 2),
    ("GBP", "Livre sterling", "£", 2), ("CHF", "Franc suisse", "CHF", 2),
    ("JPY", "Yen japonais", "¥", 0), ("CAD", "Dollar canadien", "$", 2),
    ("AUD", "Dollar australien", "$", 2), ("SEK", "Couronne suédoise", "kr", 2),
    ("NOK", "Couronne norvégienne", "kr", 2), ("DKK", "Couronne danoise", "kr", 2),
    ("PLN", "Złoty polonais", "zł", 2),
]
# Jeu de secours UNIQUEMENT si API injoignable ET base vide (signalé à l'écran).
TAUX_DEMO = {"USD": "1.07", "GBP": "0.84", "CHF": "0.94", "JPY": "163.0",
             "CAD": "1.47", "AUD": "1.62", "SEK": "11.3", "NOK": "11.6",
             "DKK": "7.46", "PLN": "4.30"}


def assurer_devises():
    for code, nom, symbole, dec in DEVISES:
        Devise.objects.get_or_create(code=code, defaults={
            "nom": nom, "symbole": symbole, "decimales": dec})


def _get_json(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": "DeviseFlow-POC/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as reponse:
        return json.loads(reponse.read().decode("utf-8"))


def recuperer_taux():
    """Récupère les derniers taux EUR→X, les persiste, retourne (taux, meta).

    taux : dict code -> Decimal (pour 1 EUR). meta : source, date, état API.
    """
    assurer_devises()
    symboles = ",".join(c for c, *_ in DEVISES if c != "EUR")
    url = f"{settings.FRANKFURTER_BASE_URL}/latest?base=EUR&symbols={symboles}"
    try:
        data = _get_json(url)
        date_taux = date.fromisoformat(data["date"])
        taux = {"EUR": Decimal("1")}
        for code, valeur in data["rates"].items():
            taux[code] = Decimal(str(valeur))
            TauxChange.objects.update_or_create(
                base_id="EUR", devise_id=code, date_taux=date_taux,
                source="Frankfurter (BCE)", defaults={"taux": taux[code]})
        return taux, {"source": "Frankfurter — taux de référence BCE",
                      "date_taux": date_taux, "api_ok": True,
                      "recupere_le": timezone.now(), "demo": False}
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, InvalidOperation):
        return _taux_fallback()


def _taux_fallback():
    """Dernier taux connu en base, sinon démonstration signalée."""
    taux, date_taux = {"EUR": Decimal("1")}, None
    for code, *_ in DEVISES:
        if code == "EUR":
            continue
        dernier = (TauxChange.objects.filter(base_id="EUR", devise_id=code)
                   .order_by("-date_taux").first())
        if dernier:
            taux[code] = dernier.taux
            date_taux = max(date_taux, dernier.date_taux) if date_taux else dernier.date_taux
    if len(taux) > 1:
        return taux, {"source": "Cache local — dernier taux connu (API indisponible)",
                      "date_taux": date_taux, "api_ok": False,
                      "recupere_le": timezone.now(), "demo": False}
    taux.update({c: Decimal(v) for c, v in TAUX_DEMO.items()})
    return taux, {"source": "DÉMONSTRATION — API indisponible et base vide",
                  "date_taux": date.today(), "api_ok": False,
                  "recupere_le": timezone.now(), "demo": True}


def taux_croise(taux, source, cible):
    """Taux source→cible calculé via la base EUR : taux[cible] / taux[source]."""
    if source not in taux or cible not in taux:
        raise ValueError("Devise inconnue ou taux indisponible.")
    return taux[cible] / taux[source]


def convertir(montant, source, cible, taux):
    if montant is None or montant <= 0:
        raise ValueError("Le montant doit être strictement positif.")
    croise = taux_croise(taux, source, cible)
    return (montant * croise).quantize(Decimal("0.01")), croise


def historique(source, cible, jours=30):
    """Historique du taux croisé : API si possible, sinon base locale."""
    fin = date.today()
    debut = fin - timedelta(days=jours)
    symboles = ",".join(sorted({source, cible} - {"EUR"})) or "USD"
    url = (f"{settings.FRANKFURTER_BASE_URL}/{debut.isoformat()}..{fin.isoformat()}"
           f"?base=EUR&symbols={symboles}")
    try:
        data = _get_json(url)
        points = []
        for jour in sorted(data["rates"]):
            r = {"EUR": Decimal("1")}
            r.update({c: Decimal(str(v)) for c, v in data["rates"][jour].items()})
            if source in r and cible in r:
                points.append((jour, float(taux_croise(r, source, cible))))
        if points:
            return points, True
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, AttributeError, TypeError):
        pass
    # Fallback : points reconstruits depuis les taux persistés en base.
    points = []
    dates = (TauxChange.objects.filter(base_id="EUR")
             .values_list("date_taux", flat=True).distinct().order_by("date_taux"))
    for jour in dates:
        r = {"EUR": Decimal("1")}
        for t in TauxChange.objects.filter(base_id="EUR", date_taux=jour):
            r[t.devise_id] = t.taux
        if source in r and cible in r:
            points.append((jour.isoformat(), float(taux_croise(r, source, cible))))
    return points, False
