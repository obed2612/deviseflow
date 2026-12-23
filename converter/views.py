"""Vue unique du POC : convertisseur + historique + taux + alertes."""
import json
from decimal import Decimal

from django.shortcuts import redirect, render

from .forms import AlerteForm, ConversionForm
from .models import Alerte, Conversion
from .services import convertir, historique, recuperer_taux, taux_croise


def index(request):
    taux, meta = recuperer_taux()
    resultat = taux_applique = None
    source, cible = "EUR", "USD"
    form = ConversionForm(request.POST or None)
    if request.method == "POST" and "convertir" in request.POST and form.is_valid():
        d = form.cleaned_data
        source, cible = d["source"], d["cible"]
        resultat, taux_applique = convertir(d["montant"], source, cible, taux)
        Conversion.objects.create(
            montant=d["montant"], devise_source_id=source, devise_cible_id=cible,
            taux_applique=taux_applique, resultat=resultat,
            date_taux=meta["date_taux"], source=meta["source"])
    elif request.method == "POST" and "alerte" in request.POST:
        af = AlerteForm(request.POST)
        if af.is_valid():
            d = af.cleaned_data
            Alerte.objects.create(devise_source_id=d["source"],
                                  devise_cible_id=d["cible"],
                                  seuil=d["seuil"], sens=d["sens"])
        return redirect("index")
    else:
        source = request.GET.get("source", "EUR")
        cible = request.GET.get("cible", "USD")
        if source not in taux: source = "EUR"
        if cible not in taux: cible = "USD"
        form = ConversionForm(initial={"montant": Decimal("100"),
                                       "source": source, "cible": cible})
        resultat, taux_applique = convertir(Decimal("100"), source, cible, taux)

    points, histo_api = historique(source, cible)
    alertes = []
    for a in Alerte.objects.filter(active=True).order_by("-cree_le")[:10]:
        try:
            actuel = taux_croise(taux, a.devise_source_id, a.devise_cible_id)
        except ValueError:
            continue
        alertes.append({"alerte": a, "actuel": actuel,
                        "declenchee": a.declenchee(actuel)})

    return render(request, "converter/index.html", {
        "form": form, "alerte_form": AlerteForm(),
        "resultat": resultat, "taux_applique": taux_applique,
        "source": source, "cible": cible, "meta": meta,
        "taux_table": sorted((c, v) for c, v in taux.items() if c != "EUR"),
        "points_json": json.dumps(points), "histo_api": histo_api,
        "conversions": Conversion.objects.all()[:8],
        "alertes": alertes,
    })
