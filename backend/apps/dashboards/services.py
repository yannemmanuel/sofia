from datetime import timedelta

from django.db.models import Avg, Count, IntegerField, OuterRef, Subquery, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.alerts.models import Alerte, OUVERTS
from apps.kpis.models import KPISnapshot


def classement_magasins(magasin_ids=None):
    """Classe les magasins du périmètre par risque décroissant, à partir du dernier `KPISnapshot`
    disponible PAR magasin (et non d'une date commune à tous) : un magasin dont le recalcul a du
    retard reste visible dans le classement plutôt que d'en disparaître silencieusement."""
    dernieres_dates = (
        KPISnapshot.objects.filter(magasin=OuterRef("magasin"))
        .order_by("-date_snapshot")
        .values("date_snapshot")[:1]
    )
    alertes_ouvertes = (
        Alerte.objects.filter(magasin=OuterRef("magasin"), statut__in=OUVERTS)
        .order_by()
        .values("magasin")
        .annotate(c=Count("id"))
        .values("c")
    )

    queryset = (
        KPISnapshot.objects.select_related("magasin")
        .filter(date_snapshot=Subquery(dernieres_dates))
        .annotate(nb_alertes_ouvertes=Coalesce(Subquery(alertes_ouvertes, output_field=IntegerField()), 0))
    )
    if magasin_ids is not None:
        queryset = queryset.filter(magasin_id__in=magasin_ids)
    return queryset.order_by("-taux_rupture", "-taux_dormance")


def tendances(magasin_ids=None, jours=30):
    """Série temporelle (un point par jour) des indicateurs agrégés du périmètre sur les `jours`
    derniers jours : alimente les graphiques de tendance des tableaux de bord."""
    depuis = timezone.localdate() - timedelta(days=jours)
    queryset = KPISnapshot.objects.filter(date_snapshot__gte=depuis)
    if magasin_ids is not None:
        queryset = queryset.filter(magasin_id__in=magasin_ids)

    points = list(
        queryset.values("date_snapshot")
        .annotate(
            valeur_totale_stock=Sum("valeur_totale_stock"),
            couverture_moyenne_jours=Avg("couverture_moyenne_jours"),
            nb_ruptures=Sum("nb_ruptures"),
            nb_dormants=Sum("nb_dormants"),
            nb_couples_suivis=Sum("nb_couples_suivis"),
        )
        .order_by("date_snapshot")
    )
    for point in points:
        nb = point["nb_couples_suivis"] or 0
        point["taux_rupture"] = (point["nb_ruptures"] or 0) / nb if nb else 0
        point["taux_dormance"] = (point["nb_dormants"] or 0) / nb if nb else 0
    return points


def top_risques(queryset, limite=10):
    """Couples (article, magasin) les plus prioritaires à réapprovisionner dans le périmètre
    fourni (queryset `ScoreApprovisionnement` déjà filtré par l'appelant)."""
    return queryset.filter(score_priorite__gt=0).order_by("-score_priorite")[:limite]


def besoins_urgents(queryset, limite=10):
    """Couples (article, magasin) dont le besoin complémentaire projeté est le plus important
    dans le périmètre fourni (queryset `PrevisionConsommation` déjà filtré par l'appelant)."""
    return queryset.filter(besoin_complementaire__gt=0).order_by("-besoin_complementaire")[:limite]
