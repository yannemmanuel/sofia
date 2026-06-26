import logging
from datetime import timedelta
from decimal import Decimal

from django.db.models import Case, DecimalField, F, Max, Sum, When
from django.utils import timezone

from apps.data_imports.models import MouvementStock, TypeMouvement
from apps.references.models import Article

from .models import StockTheorique

logger = logging.getLogger("sodeci")

ENTRANTS = list(TypeMouvement.mouvements_entrants())
SORTANTS = list(TypeMouvement.mouvements_sortants())


def recalculer_stock_theorique(magasin_ids=None, article_ids=None, fenetre_consommation_jours=90):
    """Recalcule `StockTheorique` pour les couples (article, magasin) concernés à partir de
    l'historique complet des mouvements importés. Conçu pour n'exécuter que 3 requêtes agrégées
    quel que soit le nombre de couples traités (pas de boucle de requêtes par article).

    Si `magasin_ids`/`article_ids` sont fournis, seul le périmètre impacté par le dernier import
    est recalculé (perf) ; sans filtre, recalcule l'intégralité du référentiel (ex. tâche de
    réconciliation planifiée).
    """
    queryset = MouvementStock.objects.all()
    if magasin_ids:
        queryset = queryset.filter(magasin_id__in=magasin_ids)
    if article_ids:
        queryset = queryset.filter(article_id__in=article_ids)

    paires = list(queryset.values_list("article_id", "magasin_id").distinct())
    if not paires:
        return []

    aujourdhui = timezone.localdate()
    debut_fenetre = aujourdhui - timedelta(days=fenetre_consommation_jours)

    quantite_signee_expr = Case(
        *[When(type_mouvement=t, then=F("quantite")) for t in ENTRANTS],
        *[When(type_mouvement=t, then=-F("quantite")) for t in SORTANTS],
        default=0,
        output_field=DecimalField(max_digits=16, decimal_places=2),
    )

    agregats = (
        queryset.values("article_id", "magasin_id")
        .annotate(
            quantite_theorique=Sum(quantite_signee_expr),
            derniere_entree_le=Max(Case(When(type_mouvement__in=ENTRANTS, then=F("date_mouvement")))),
            derniere_sortie_le=Max(Case(When(type_mouvement__in=SORTANTS, then=F("date_mouvement")))),
        )
    )
    index_agregats = {(a["article_id"], a["magasin_id"]): a for a in agregats}

    agregats_consommation = (
        queryset.filter(type_mouvement__in=SORTANTS, date_mouvement__gte=debut_fenetre)
        .values("article_id", "magasin_id")
        .annotate(total_sorties=Sum("quantite"))
    )
    index_consommation = {
        (a["article_id"], a["magasin_id"]): a["total_sorties"] for a in agregats_consommation
    }

    prix_par_article = dict(Article.objects.values_list("id", "prix_unitaire_moyen"))

    resultats = []
    for article_id, magasin_id in paires:
        agg = index_agregats[(article_id, magasin_id)]
        quantite_theorique = agg["quantite_theorique"] or Decimal("0")
        total_sorties_fenetre = index_consommation.get((article_id, magasin_id)) or Decimal("0")
        consommation_moyenne = total_sorties_fenetre / Decimal(fenetre_consommation_jours)
        couverture_jours = (
            (quantite_theorique / consommation_moyenne) if consommation_moyenne > 0 else None
        )
        prix_unitaire = prix_par_article.get(article_id) or Decimal("0")

        stock, _ = StockTheorique.objects.update_or_create(
            article_id=article_id,
            magasin_id=magasin_id,
            defaults={
                "quantite_theorique": quantite_theorique,
                "valeur_theorique": quantite_theorique * prix_unitaire,
                "derniere_entree_le": agg["derniere_entree_le"],
                "derniere_sortie_le": agg["derniere_sortie_le"],
                "consommation_moyenne_journaliere": consommation_moyenne,
                "couverture_jours": couverture_jours,
            },
        )
        resultats.append(stock)

    logger.info("Stock théorique recalculé pour %s couple(s) article/magasin", len(resultats))
    return resultats
