import logging
from decimal import Decimal

from django.conf import settings

from apps.core.utils import borner, classifier_niveau_risque, diviser_securise
from apps.references.models import ParametreStock
from apps.stock.models import StockTheorique

from .models import ScoreApprovisionnement

logger = logging.getLogger("sodeci")

DELAI_APPROVISIONNEMENT_PAR_DEFAUT_JOURS = 15


def _score_rupture(couverture_jours, quantite_theorique, delai_approvisionnement_jours, seuil_alerte_jours):
    """0 = aucun risque, 100 = rupture avérée ou imminente. Compare la couverture de stock au
    délai d'approvisionnement réel : une couverture inférieure au délai signifie que la rupture
    surviendra avant même l'arrivée d'une commande, ce qui est plus parlant qu'un seuil de jours
    absolu identique pour tous les fournisseurs."""
    if quantite_theorique <= 0:
        return Decimal("100")
    if couverture_jours is None:
        return Decimal("0")

    marge = float(couverture_jours) - delai_approvisionnement_jours
    if marge <= 0:
        deficit = min(-marge, delai_approvisionnement_jours)
        score = 70 + 30 * diviser_securise(deficit, delai_approvisionnement_jours)
    else:
        score = 70 * max(0.0, 1 - diviser_securise(marge, seuil_alerte_jours))
    return Decimal(str(round(borner(score, 0, 100), 2)))


def _score_dormance(jours_depuis_derniere_sortie, quantite_theorique, seuil_dormance_jours):
    """0 = consommation récente, 100 = aucune sortie depuis au moins `seuil_dormance_jours`
    (ou jamais aucune sortie alors qu'il y a du stock, signal de dormance maximal)."""
    if quantite_theorique <= 0:
        return Decimal("0")
    if jours_depuis_derniere_sortie is None:
        return Decimal("100")
    score = borner(100 * diviser_securise(jours_depuis_derniere_sortie, seuil_dormance_jours), 0, 100)
    return Decimal(str(round(score, 2)))


def _score_priorite(score_rupture, score_dormance):
    """Priorité de réapprovisionnement = urgence de rupture, atténuée (jusqu'à -50%) si
    l'article est dormant : un stock proche de zéro mais que personne ne consomme n'est pas
    une priorité d'achat, c'est un signal de dormance à traiter autrement (cf. apps.alerts)."""
    score = float(score_rupture) * (1 - 0.5 * float(score_dormance) / 100)
    return Decimal(str(round(borner(score, 0, 100), 2)))


def calculer_scores(magasin_ids=None, article_ids=None):
    """Recalcule `ScoreApprovisionnement` (rupture, dormance, priorité) pour les couples
    (article, magasin) du périmètre fourni, à partir de `StockTheorique` et des délais
    d'approvisionnement configurés (`ParametreStock`).

    Calcul déterministe par règles métier pondérées (pas un modèle boîte noire) : reste
    auditable et explicable à un utilisateur métier, condition nécessaire pour qu'un score
    soit réellement actionnable dans une aide à la décision. Cf. rapport pour les pistes
    d'évolution (ex. pondération par criticité article, apprentissage supervisé sur l'historique
    des ruptures réelles).
    """
    seuils = settings.METIER_DEFAUTS
    seuil_dormance_jours = seuils["SEUIL_DORMANCE_JOURS"]
    seuil_alerte_jours = seuils["SEUIL_COUVERTURE_ALERTE_JOURS"]

    queryset = StockTheorique.objects.select_related("article", "magasin")
    if magasin_ids:
        queryset = queryset.filter(magasin_id__in=magasin_ids)
    if article_ids:
        queryset = queryset.filter(article_id__in=article_ids)
    stocks = list(queryset)
    if not stocks:
        return []

    delais = {
        (article_id, magasin_id): delai
        for article_id, magasin_id, delai in ParametreStock.objects.filter(actif=True).values_list(
            "article_id", "magasin_id", "delai_approvisionnement_jours"
        )
    }

    resultats = []
    for stock in stocks:
        delai = delais.get((stock.article_id, stock.magasin_id), DELAI_APPROVISIONNEMENT_PAR_DEFAUT_JOURS)

        score_rupture = _score_rupture(
            stock.couverture_jours, stock.quantite_theorique, delai, seuil_alerte_jours
        )
        score_dormance = _score_dormance(
            stock.jours_depuis_derniere_sortie, stock.quantite_theorique, seuil_dormance_jours
        )
        score_priorite = _score_priorite(score_rupture, score_dormance)

        score, _ = ScoreApprovisionnement.objects.update_or_create(
            article_id=stock.article_id,
            magasin_id=stock.magasin_id,
            defaults={
                "score_rupture": score_rupture,
                "niveau_rupture": classifier_niveau_risque(score_rupture),
                "score_dormance": score_dormance,
                "niveau_dormance": classifier_niveau_risque(score_dormance),
                "score_priorite": score_priorite,
                "niveau_priorite": classifier_niveau_risque(score_priorite),
            },
        )
        resultats.append(score)

    logger.info("Scores recalculés pour %s couple(s) article/magasin", len(resultats))
    return resultats
