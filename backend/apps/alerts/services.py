import logging
from decimal import Decimal

from django.conf import settings
from django.db.models import Count
from django.utils import timezone

from apps.core.models import NiveauRisque
from apps.core.utils import borner, classifier_niveau_risque, diviser_securise
from apps.forecasting.models import PrevisionConsommation
from apps.scoring.models import ScoreApprovisionnement
from apps.stock.models import StockTheorique

from .models import Alerte, OUVERTS, StatutAlerte, TypeAlerte

logger = logging.getLogger("sodeci")


def _detecter_ou_mettre_a_jour(type_alerte, niveau, titre, message, valeur,
                                magasin_id=None, article_id=None, import_batch_id=None):
    """Met à jour l'alerte ouverte existante pour cette identité (type + portée), ou en crée
    une nouvelle si aucune n'est ouverte. Évite qu'un même problème persistant ne génère un
    nouveau doublon à chaque exécution du pipeline."""
    existante = Alerte.objects.filter(
        type_alerte=type_alerte, magasin_id=magasin_id, article_id=article_id,
        import_batch_id=import_batch_id, statut__in=OUVERTS,
    ).first()
    if existante:
        existante.niveau = niveau
        existante.titre = titre
        existante.message = message
        existante.valeur_declenchante = valeur
        existante.save(update_fields=["niveau", "titre", "message", "valeur_declenchante", "modifie_le"])
        return existante

    return Alerte.objects.create(
        type_alerte=type_alerte, niveau=niveau, magasin_id=magasin_id, article_id=article_id,
        import_batch_id=import_batch_id, titre=titre, message=message, valeur_declenchante=valeur,
    )


def _resoudre_alertes_disparues(type_alerte, cles_actives, magasin_ids=None, article_ids=None):
    """Clôture (RESOLUE) les alertes ouvertes du type donné, dans le même périmètre que celui
    qui vient d'être analysé, dont la condition n'est plus détectée. Le périmètre est répété ici
    à l'identique de la détection pour ne jamais clôturer par erreur une alerte hors périmètre
    qui n'a simplement pas été réévaluée dans cette exécution."""
    queryset = Alerte.objects.filter(type_alerte=type_alerte, statut__in=OUVERTS)
    if magasin_ids:
        queryset = queryset.filter(magasin_id__in=magasin_ids)
    if article_ids:
        queryset = queryset.filter(article_id__in=article_ids)

    a_resoudre = [a for a in queryset if (a.magasin_id, a.article_id) not in cles_actives]
    for alerte in a_resoudre:
        alerte.statut = StatutAlerte.RESOLUE
        alerte.resolue_le = timezone.now()
        alerte.save(update_fields=["statut", "resolue_le", "modifie_le"])
    return len(a_resoudre)


def _generer_alertes_rupture(magasin_ids, article_ids):
    queryset = ScoreApprovisionnement.objects.select_related("article", "magasin").filter(
        niveau_rupture__in=[NiveauRisque.ELEVE, NiveauRisque.CRITIQUE]
    )
    if magasin_ids:
        queryset = queryset.filter(magasin_id__in=magasin_ids)
    if article_ids:
        queryset = queryset.filter(article_id__in=article_ids)

    cles_actives = set()
    for score in queryset:
        cles_actives.add((score.magasin_id, score.article_id))
        _detecter_ou_mettre_a_jour(
            type_alerte=TypeAlerte.RUPTURE,
            niveau=score.niveau_rupture,
            magasin_id=score.magasin_id,
            article_id=score.article_id,
            titre=f"Risque de rupture — {score.article.code_article} @ {score.magasin.code}",
            message=(
                f"Score de rupture {score.score_rupture}/100 pour « {score.article.designation} » "
                f"au magasin {score.magasin.nom}."
            ),
            valeur=score.score_rupture,
        )
    _resoudre_alertes_disparues(TypeAlerte.RUPTURE, cles_actives, magasin_ids, article_ids)
    return len(cles_actives)


def _generer_alertes_stock_negatif(magasin_ids, article_ids):
    queryset = StockTheorique.objects.select_related("article", "magasin").filter(quantite_theorique__lt=0)
    if magasin_ids:
        queryset = queryset.filter(magasin_id__in=magasin_ids)
    if article_ids:
        queryset = queryset.filter(article_id__in=article_ids)

    cles_actives = set()
    for stock in queryset:
        cles_actives.add((stock.magasin_id, stock.article_id))
        _detecter_ou_mettre_a_jour(
            type_alerte=TypeAlerte.STOCK_NEGATIF,
            niveau=NiveauRisque.CRITIQUE,
            magasin_id=stock.magasin_id,
            article_id=stock.article_id,
            titre=f"Stock théorique négatif — {stock.article.code_article} @ {stock.magasin.code}",
            message=(
                f"Quantité théorique de {stock.quantite_theorique} pour « {stock.article.designation} » : "
                "incohérence probable dans l'historique des mouvements importés."
            ),
            valeur=stock.quantite_theorique,
        )
    _resoudre_alertes_disparues(TypeAlerte.STOCK_NEGATIF, cles_actives, magasin_ids, article_ids)
    return len(cles_actives)


def _generer_alertes_dormance(magasin_ids, article_ids):
    queryset = ScoreApprovisionnement.objects.select_related("article", "magasin").filter(
        niveau_dormance__in=[NiveauRisque.ELEVE, NiveauRisque.CRITIQUE]
    )
    if magasin_ids:
        queryset = queryset.filter(magasin_id__in=magasin_ids)
    if article_ids:
        queryset = queryset.filter(article_id__in=article_ids)

    cles_actives = set()
    for score in queryset:
        cles_actives.add((score.magasin_id, score.article_id))
        _detecter_ou_mettre_a_jour(
            type_alerte=TypeAlerte.DORMANCE,
            niveau=score.niveau_dormance,
            magasin_id=score.magasin_id,
            article_id=score.article_id,
            titre=f"Stock dormant — {score.article.code_article} @ {score.magasin.code}",
            message=(
                f"Score de dormance {score.score_dormance}/100 pour « {score.article.designation} » "
                f"au magasin {score.magasin.nom} : capital potentiellement immobilisé inutilement."
            ),
            valeur=score.score_dormance,
        )
    _resoudre_alertes_disparues(TypeAlerte.DORMANCE, cles_actives, magasin_ids, article_ids)
    return len(cles_actives)


def _generer_alertes_besoin_previsionnel(magasin_ids, article_ids):
    queryset = PrevisionConsommation.objects.select_related("article", "magasin").filter(
        besoin_complementaire__gt=0
    )
    if magasin_ids:
        queryset = queryset.filter(magasin_id__in=magasin_ids)
    if article_ids:
        queryset = queryset.filter(article_id__in=article_ids)

    cles_actives = set()
    for prevision in queryset:
        ratio = diviser_securise(float(prevision.besoin_complementaire), float(prevision.consommation_prevue_totale))
        niveau = classifier_niveau_risque(borner(ratio * 100, 0, 100))
        cles_actives.add((prevision.magasin_id, prevision.article_id))
        _detecter_ou_mettre_a_jour(
            type_alerte=TypeAlerte.BESOIN_PREVISIONNEL,
            niveau=niveau,
            magasin_id=prevision.magasin_id,
            article_id=prevision.article_id,
            titre=f"Besoin futur non couvert — {prevision.article.code_article} @ {prevision.magasin.code}",
            message=(
                f"Stock projeté insuffisant de {prevision.besoin_complementaire} unité(s) sur "
                f"{prevision.horizon_jours} jours (méthode : {prevision.get_methode_display()})."
            ),
            valeur=prevision.besoin_complementaire,
        )
    _resoudre_alertes_disparues(TypeAlerte.BESOIN_PREVISIONNEL, cles_actives, magasin_ids, article_ids)
    return len(cles_actives)


def generer_alertes(magasin_ids=None, article_ids=None):
    """Détecte et synchronise les alertes multiniveaux (rupture, stock négatif, dormance, besoin
    prévisionnel non couvert) à partir des signaux déjà calculés par `apps.stock`,
    `apps.scoring` et `apps.forecasting`.

    Idempotent : une alerte déjà ouverte pour le même problème est mise à jour sans doublon, et
    se clôture automatiquement dès que la condition disparaît. Conçu pour être déclenché en
    quasi temps réel à la fin du pipeline post-import (périmètre = magasins/articles impactés),
    et par une tâche planifiée sur le périmètre complet (ex. dormance qui évolue avec le temps).
    """
    resultats = {
        "rupture": _generer_alertes_rupture(magasin_ids, article_ids),
        "stock_negatif": _generer_alertes_stock_negatif(magasin_ids, article_ids),
        "dormance": _generer_alertes_dormance(magasin_ids, article_ids),
        "besoin_previsionnel": _generer_alertes_besoin_previsionnel(magasin_ids, article_ids),
    }
    logger.info("Alertes synchronisées : %s", resultats)
    return resultats


def generer_alerte_qualite_import(import_batch):
    """Alerte de qualité de données, déclenchée juste après le traitement d'un import si son
    taux de rejet dépasse `TAUX_REJET_IMPORT_ALERTE` — signal direct des limites du système
    source (JADE) sur ce lot précis. Contrairement aux autres types, un lot d'import est un
    événement ponctuel (jamais retraité) : pas de logique de résolution automatique ici, seule
    une prise en charge manuelle clôture cette alerte.
    """
    seuil = settings.METIER_DEFAUTS["TAUX_REJET_IMPORT_ALERTE"]
    if import_batch.taux_rejet <= seuil:
        return None

    niveau = NiveauRisque.CRITIQUE if import_batch.taux_rejet >= seuil * 3 else NiveauRisque.ELEVE
    return _detecter_ou_mettre_a_jour(
        type_alerte=TypeAlerte.QUALITE_IMPORT,
        niveau=niveau,
        magasin_id=import_batch.magasin_cible_id,
        article_id=None,
        import_batch_id=import_batch.id,
        titre=f"Qualité de données dégradée — import #{import_batch.id}",
        message=(
            f"{import_batch.nb_lignes_rejetees}/{import_batch.nb_lignes_total} lignes rejetées "
            f"({import_batch.taux_rejet:.1%}) sur le fichier « {import_batch.nom_fichier_original} »."
        ),
        valeur=Decimal(str(import_batch.taux_rejet)),
    )


def compter_par_niveau(queryset):
    """Nombre d'alertes ouvertes par niveau de sévérité dans le queryset fourni (déjà filtré par
    périmètre/statut par l'appelant). Partagé par `AlerteViewSet.compteurs` et par
    `apps.dashboards` pour alimenter les badges des tableaux de bord sans dupliquer le calcul."""
    compteurs = queryset.values("niveau").annotate(total=Count("id"))
    donnees = {niveau: 0 for niveau in NiveauRisque.values}
    donnees.update({c["niveau"]: c["total"] for c in compteurs})
    donnees["total"] = sum(donnees[n] for n in NiveauRisque.values)
    return donnees
