import logging
import math
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

import pandas as pd
from django.conf import settings
from django.db.models import Sum
from django.db.models.functions import TruncWeek
from django.utils import timezone

from apps.data_imports.models import MouvementStock, TypeMouvement
from apps.stock.models import StockTheorique

from .models import MethodePrevision, PrevisionConsommation

logger = logging.getLogger("sodeci")

SORTANTS = list(TypeMouvement.mouvements_sortants())

NB_SEMAINES_HISTORIQUE = 52
NB_SEMAINES_MIN_POUR_HOLT = 8


def _prevoir_consommation_hebdomadaire(serie_hebdo):
    """`serie_hebdo` : série pandas (index hebdomadaire régulier, zéros explicites sur les
    semaines sans sortie). Retourne (methode, consommation_hebdo_prevue).

    Tente un lissage de Holt à tendance amortie (capture une tendance haussière/baissière) si
    l'historique est suffisant ; repli sur la moyenne mobile sinon ou en cas d'échec numérique
    (une série courte, constante ou nulle fait facilement diverger l'optimiseur de statsmodels :
    mieux vaut un repli simple et robuste qu'une prévision aberrante).
    """
    if len(serie_hebdo) >= NB_SEMAINES_MIN_POUR_HOLT and serie_hebdo.sum() > 0:
        try:
            from statsmodels.tsa.holtwinters import Holt

            modele = Holt(serie_hebdo, damped_trend=True, initialization_method="estimated").fit()
            prevision = max(0.0, float(pd.Series(modele.forecast(1)).iloc[0]))
            return MethodePrevision.HOLT, prevision
        except Exception:
            logger.warning(
                "Échec d'ajustement Holt (série de %s points), repli sur moyenne mobile", len(serie_hebdo)
            )

    return MethodePrevision.MOYENNE_MOBILE, float(serie_hebdo.mean())


def calculer_previsions(magasin_ids=None, article_ids=None, horizon_jours=None):
    """Recalcule `PrevisionConsommation` pour les couples (article, magasin) ayant un historique
    de sorties, à partir d'une série hebdomadaire reconstituée depuis `MouvementStock` (jusqu'à
    `NB_SEMAINES_HISTORIQUE` semaines en arrière).

    Une seule requête groupée alimente toutes les séries (pas de boucle de requêtes par couple) ;
    seul l'ajustement du modèle de prévision est fait en Python, par couple, car aucune librairie
    ne vectorise ce calcul nativement par groupe en base de données.
    """
    horizon_jours = horizon_jours or settings.METIER_DEFAUTS["HORIZON_PREVISION_JOURS"]
    horizon_semaines = max(1, math.ceil(horizon_jours / 7))

    fin = timezone.localdate()
    debut = fin - timedelta(weeks=NB_SEMAINES_HISTORIQUE)

    queryset = MouvementStock.objects.filter(
        type_mouvement__in=SORTANTS, date_mouvement__gte=debut, date_mouvement__lte=fin,
    )
    if magasin_ids:
        queryset = queryset.filter(magasin_id__in=magasin_ids)
    if article_ids:
        queryset = queryset.filter(article_id__in=article_ids)

    lignes = (
        queryset.annotate(semaine=TruncWeek("date_mouvement"))
        .values("article_id", "magasin_id", "semaine")
        .annotate(total=Sum("quantite"))
    )

    series_brutes = defaultdict(dict)
    for ligne in lignes:
        series_brutes[(ligne["article_id"], ligne["magasin_id"])][ligne["semaine"]] = float(ligne["total"])
    if not series_brutes:
        return []

    article_ids_concernes = {a for a, _ in series_brutes}
    magasin_ids_concernes = {m for _, m in series_brutes}
    stocks_actuels = {
        (s.article_id, s.magasin_id): s.quantite_theorique
        for s in StockTheorique.objects.filter(
            article_id__in=article_ids_concernes, magasin_id__in=magasin_ids_concernes
        )
    }

    resultats = []
    for (article_id, magasin_id), valeurs in series_brutes.items():
        premiere_semaine = min(valeurs)
        index = pd.date_range(start=premiere_semaine, end=fin, freq="7D")
        serie_hebdo = pd.Series([valeurs.get(d.date(), 0.0) for d in index], index=index)

        methode, prevision_hebdo = _prevoir_consommation_hebdomadaire(serie_hebdo)
        consommation_prevue_totale = Decimal(str(round(prevision_hebdo * horizon_semaines, 2)))
        consommation_prevue_journaliere = Decimal(str(round(prevision_hebdo / 7, 4)))

        stock_actuel = stocks_actuels.get((article_id, magasin_id))
        stock_projete = (stock_actuel - consommation_prevue_totale) if stock_actuel is not None else None
        besoin_complementaire = max(Decimal("0"), -stock_projete) if stock_projete is not None else Decimal("0")

        prevision, _ = PrevisionConsommation.objects.update_or_create(
            article_id=article_id,
            magasin_id=magasin_id,
            defaults={
                "methode": methode,
                "horizon_jours": horizon_jours,
                "nb_semaines_historique": len(serie_hebdo),
                "consommation_prevue_totale": consommation_prevue_totale,
                "consommation_prevue_journaliere": consommation_prevue_journaliere,
                "stock_projete_fin_horizon": stock_projete,
                "besoin_complementaire": besoin_complementaire,
            },
        )
        resultats.append(prevision)

    logger.info("Prévisions recalculées pour %s couple(s) article/magasin", len(resultats))
    return resultats
