import logging
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db.models import Avg, Count, Max, Q, Sum
from django.utils import timezone

from apps.stock.models import StockTheorique

from .models import KPISnapshot

logger = logging.getLogger("sodeci")


def calculer_kpis_du_jour(magasin_ids=None, date_snapshot=None):
    """Recalcule `KPISnapshot` (un par magasin) à partir de `StockTheorique`, en une seule
    requête agrégée groupée par magasin (pas de boucle de requêtes par couple article/magasin).

    Appelé par le pipeline post-import (périmètre = magasins impactés par le dernier import)
    et par une tâche planifiée quotidienne (périmètre complet, pour les magasins sans mouvement
    récent mais dont les indicateurs doivent rester à jour, ex. dormance qui augmente avec le
    temps qui passe sans aucun nouvel import).
    """
    date_snapshot = date_snapshot or timezone.localdate()
    seuils = settings.METIER_DEFAUTS
    cutoff_dormance = date_snapshot - timedelta(days=seuils["SEUIL_DORMANCE_JOURS"])
    seuil_critique = seuils["SEUIL_COUVERTURE_CRITIQUE_JOURS"]
    seuil_alerte = seuils["SEUIL_COUVERTURE_ALERTE_JOURS"]

    queryset = StockTheorique.objects.all()
    if magasin_ids:
        queryset = queryset.filter(magasin_id__in=magasin_ids)

    agregats = queryset.values("magasin_id").annotate(
        nb_couples_suivis=Count("id"),
        valeur_totale_stock=Sum("valeur_theorique"),
        couverture_moyenne_jours=Avg("couverture_jours"),
        nb_ruptures=Count(
            "id", filter=Q(quantite_theorique__lte=0) | Q(couverture_jours__lte=seuil_critique)
        ),
        nb_alertes_couverture=Count(
            "id", filter=Q(couverture_jours__gt=seuil_critique, couverture_jours__lte=seuil_alerte)
        ),
        nb_dormants=Count(
            "id", filter=Q(derniere_sortie_le__isnull=True) | Q(derniere_sortie_le__lte=cutoff_dormance)
        ),
        nb_stocks_negatifs=Count("id", filter=Q(quantite_theorique__lt=0)),
    )

    def taux(numerateur, total):
        return (Decimal(numerateur) / Decimal(total)) if total else Decimal("0")

    resultats = []
    for ligne in agregats:
        nb = ligne["nb_couples_suivis"] or 0
        snapshot, _ = KPISnapshot.objects.update_or_create(
            magasin_id=ligne["magasin_id"],
            date_snapshot=date_snapshot,
            defaults={
                "nb_couples_suivis": nb,
                "valeur_totale_stock": ligne["valeur_totale_stock"] or Decimal("0"),
                "couverture_moyenne_jours": ligne["couverture_moyenne_jours"],
                "nb_ruptures": ligne["nb_ruptures"],
                "nb_alertes_couverture": ligne["nb_alertes_couverture"],
                "nb_dormants": ligne["nb_dormants"],
                "nb_stocks_negatifs": ligne["nb_stocks_negatifs"],
                "taux_rupture": taux(ligne["nb_ruptures"], nb),
                "taux_dormance": taux(ligne["nb_dormants"], nb),
                "taux_stock_negatif": taux(ligne["nb_stocks_negatifs"], nb),
            },
        )
        resultats.append(snapshot)

    logger.info("KPI recalculés pour %s magasin(s) (%s)", len(resultats), date_snapshot)
    return resultats


def synthetiser(queryset):
    """Agrège un queryset de `KPISnapshot` (déjà filtré par périmètre/recherche) à la date la plus
    récente qu'il contient, en un unique indicateur consolidé. Partagé par `KPISnapshotViewSet
    .synthese` et par `apps.dashboards` pour ne pas dupliquer le calcul des taux à partir des
    compteurs bruts. Retourne `None` si le queryset est vide (aucun snapshot dans le périmètre)."""
    derniere_date = queryset.aggregate(d=Max("date_snapshot"))["d"]
    if derniere_date is None:
        return None

    agregat = queryset.filter(date_snapshot=derniere_date).aggregate(
        nb_magasins=Count("magasin", distinct=True),
        nb_couples_suivis=Sum("nb_couples_suivis"),
        valeur_totale_stock=Sum("valeur_totale_stock"),
        couverture_moyenne_jours=Avg("couverture_moyenne_jours"),
        nb_ruptures=Sum("nb_ruptures"),
        nb_alertes_couverture=Sum("nb_alertes_couverture"),
        nb_dormants=Sum("nb_dormants"),
        nb_stocks_negatifs=Sum("nb_stocks_negatifs"),
    )
    nb = agregat["nb_couples_suivis"] or 0
    agregat["date_snapshot"] = derniere_date
    agregat["taux_rupture"] = (agregat["nb_ruptures"] or 0) / nb if nb else 0
    agregat["taux_dormance"] = (agregat["nb_dormants"] or 0) / nb if nb else 0
    agregat["taux_stock_negatif"] = (agregat["nb_stocks_negatifs"] or 0) / nb if nb else 0
    return agregat
