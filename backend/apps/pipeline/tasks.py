import logging

from celery import shared_task

from apps.alerts.services import generer_alerte_qualite_import, generer_alertes
from apps.data_imports.models import ImportBatch
from apps.forecasting.services import calculer_previsions
from apps.kpis.services import calculer_kpis_du_jour
from apps.scoring.services import calculer_scores
from apps.stock.services import recalculer_stock_theorique

# `calculer_previsions` n'est volontairement PAS appelé dans le pipeline post-import : sa valeur
# (cf. docstring `PrevisionConsommation`) est dans la tendance hebdomadaire de moyen terme, pas
# l'instantané. La recalculer à chaque import (potentiellement plusieurs fois par jour, par
# magasin) coûterait cher (ajustement Holt par couple article/magasin) pour un gain nul : un seul
# import ne déplace pas la moyenne de 52 semaines. Elle est recalculée une fois par jour par
# `executer_recalcul_quotidien_task` ci-dessous.

logger = logging.getLogger("sodeci")


@shared_task(name="pipeline.executer_pipeline_post_import_task")
def executer_pipeline_post_import_task(import_batch_id, magasins_ids):
    """Chaîne d'analyse déclenchée après chaque import (cf. `apps.data_imports.services
    ._declencher_pipeline`) : stock théorique -> KPIs -> scoring -> alertes, recalculés uniquement
    sur le périmètre (magasins/articles) impacté par le lot importé. Les prévisions ne sont pas
    recalculées ici (voir commentaire plus bas) : alertes de type besoin_previsionnel basées sur la
    dernière prévision quotidienne disponible."""
    try:
        import_batch = ImportBatch.objects.get(id=import_batch_id)
    except ImportBatch.DoesNotExist:
        logger.warning("Pipeline post-import ignoré : ImportBatch #%s introuvable", import_batch_id)
        return

    if magasins_ids:
        article_ids = list(import_batch.mouvements.values_list("article_id", flat=True).distinct())
        recalculer_stock_theorique(magasin_ids=magasins_ids, article_ids=article_ids)
        calculer_kpis_du_jour(magasin_ids=magasins_ids)
        calculer_scores(magasin_ids=magasins_ids, article_ids=article_ids)
        generer_alertes(magasin_ids=magasins_ids, article_ids=article_ids)
    else:
        # Liste vide (≠ None) : l'import n'a aucune ligne acceptée, donc aucun magasin/article
        # n'a réellement bougé. Traité explicitement comme "rien à recalculer" : un `magasin_ids=[]`
        # propagé tel quel ferait dégénérer le `if magasin_ids:` des services sous-jacents en
        # recalcul non filtré (donc national) — l'inverse de l'intention ici.
        logger.info("Import #%s sans ligne acceptée : recalcul ignoré (aucun magasin impacté)", import_batch_id)

    generer_alerte_qualite_import(import_batch)
    logger.info("Pipeline post-import #%s terminé", import_batch_id)


@shared_task(name="pipeline.executer_recalcul_quotidien_task")
def executer_recalcul_quotidien_task():
    """Réconciliation complète planifiée (Celery Beat) : recalcule tout le référentiel, y compris
    les couples article/magasin sans mouvement récent (la dormance et la couverture évoluent avec
    le temps qui passe, même sans nouvel import)."""
    recalculer_stock_theorique()
    calculer_kpis_du_jour()
    calculer_scores()
    calculer_previsions()
    generer_alertes()
    logger.info("Recalcul quotidien complet terminé")
