import logging

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.references.models import Article, Fournisseur, Magasin

from . import parsers
from .models import ConfigurationImport, ImportBatch, LigneRejetee, MouvementStock, StatutImport

logger = logging.getLogger("sodeci")

TAILLE_LOT_BULK = 500


class ReferentielCache:
    """Charge en mémoire les référentiels nécessaires à la résolution des lignes d'un import.

    Évite une requête SQL par ligne (N+1) sur des fichiers pouvant contenir plusieurs milliers
    de lignes. Acceptable tant que le référentiel articles/magasins reste de taille modérée
    (dizaines de milliers d'entrées) ; à revoir (requêtes par lot) si ce volume croît fortement.
    """

    def __init__(self):
        self._articles = {a.code_article.strip().upper(): a for a in Article.objects.all()}
        self._magasins = {m.code.strip().upper(): m for m in Magasin.objects.all()}
        self._fournisseurs = {f.code.strip().upper(): f for f in Fournisseur.objects.all()}

    def get_article(self, code: str):
        return self._articles.get(code.strip().upper())

    def get_magasin(self, code: str):
        return self._magasins.get(code.strip().upper())

    def get_or_create_fournisseur(self, code: str, libelle: str | None):
        cle = code.strip().upper()
        fournisseur = self._fournisseurs.get(cle)
        if fournisseur is None:
            fournisseur = Fournisseur.objects.create(code=cle, raison_sociale=libelle or cle)
            self._fournisseurs[cle] = fournisseur
        return fournisseur


def traiter_import_mouvements(import_batch: ImportBatch) -> ImportBatch:
    """Pilote le traitement complet d'un lot d'import de mouvements de stock.

    Étapes : lecture fichier -> résolution des colonnes -> validation/transformation ligne à
    ligne -> écriture en base (mouvements valides + lignes rejetées) -> mise à jour du statut.
    Déclenche ensuite le pipeline d'analyse (KPI/scoring/prévision/alertes) si au moins une
    ligne a été importée avec succès.
    """
    import_batch.statut = StatutImport.EN_COURS
    import_batch.save(update_fields=["statut"])

    configuration = ConfigurationImport.objects.filter(type_import=import_batch.type_import).first()

    try:
        dataframe = parsers.lire_fichier(
            import_batch.fichier, import_batch.nom_fichier_original, configuration
        )
    except parsers.FichierImportError as exc:
        return _marquer_echec(import_batch, str(exc))

    mapping = parsers.construire_mapping_colonnes(
        list(dataframe.columns), configuration.mapping_colonnes if configuration else None
    )

    cache = ReferentielCache()
    mouvements_a_creer: list[MouvementStock] = []
    lignes_rejetees: list[LigneRejetee] = []

    # numéro de ligne humain : 1 = en-têtes, donc les données démarrent à 2
    for index, ligne in enumerate(dataframe.to_dict(orient="records"), start=2):
        try:
            donnees = parsers.valider_et_transformer_ligne(ligne, mapping, cache)
            mouvements_a_creer.append(MouvementStock(import_batch=import_batch, **donnees))
        except parsers.LigneInvalideError as exc:
            lignes_rejetees.append(
                LigneRejetee(
                    import_batch=import_batch,
                    numero_ligne=index,
                    donnees_brutes=ligne,
                    message_erreur=exc.message,
                )
            )

    with transaction.atomic():
        MouvementStock.objects.bulk_create(mouvements_a_creer, batch_size=TAILLE_LOT_BULK)
        LigneRejetee.objects.bulk_create(lignes_rejetees, batch_size=TAILLE_LOT_BULK)

        import_batch.nb_lignes_total = len(dataframe)
        import_batch.nb_lignes_importees = len(mouvements_a_creer)
        import_batch.nb_lignes_rejetees = len(lignes_rejetees)
        import_batch.date_traitement = timezone.now()

        if not mouvements_a_creer:
            import_batch.statut = StatutImport.ECHEC
            import_batch.message_erreur = "Aucune ligne valide n'a pu être importée."
        elif lignes_rejetees:
            import_batch.statut = StatutImport.PARTIEL
            import_batch.message_erreur = ""
        else:
            import_batch.statut = StatutImport.REUSSI
            import_batch.message_erreur = ""
        import_batch.save()

    logger.info(
        "Import #%s traité : %s/%s lignes importées (%s rejetées)",
        import_batch.pk, import_batch.nb_lignes_importees, import_batch.nb_lignes_total,
        import_batch.nb_lignes_rejetees,
    )

    if mouvements_a_creer:
        _declencher_pipeline(import_batch)

    return import_batch


def _marquer_echec(import_batch: ImportBatch, message: str) -> ImportBatch:
    import_batch.statut = StatutImport.ECHEC
    import_batch.message_erreur = message
    import_batch.date_traitement = timezone.now()
    import_batch.save(update_fields=["statut", "message_erreur", "date_traitement"])
    logger.warning("Import #%s en échec : %s", import_batch.pk, message)
    return import_batch


def _declencher_pipeline(import_batch: ImportBatch) -> None:
    """Lance le pipeline d'analyse post-import, en synchrone ou via Celery selon la configuration."""
    from apps.pipeline.tasks import executer_pipeline_post_import_task

    magasins_ids = list(
        import_batch.mouvements.values_list("magasin_id", flat=True).distinct()
    )
    if settings.PIPELINE_RUN_ASYNC:
        executer_pipeline_post_import_task.delay(import_batch.id, magasins_ids)
    else:
        executer_pipeline_post_import_task(import_batch.id, magasins_ids)
