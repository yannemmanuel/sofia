"""Tests d'intégration de `recalculer_stock_theorique`. L'exposition HTTP (`StockTheoriqueViewSet`,
lecture seule, filtrage par périmètre) est déjà couverte par
`apps/core/tests/test_permissions.py::TestPerimetreMagasinIntegrationAPI` ; on se concentre ici
sur l'exactitude arithmétique du recalcul (entrées/sorties, fenêtre de consommation, couverture).
"""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.data_imports.models import TypeMouvement
from apps.stock.models import StockTheorique
from apps.stock.services import recalculer_stock_theorique
from tests.factories import ArticleFactory, MagasinFactory, MouvementStockFactory

pytestmark = pytest.mark.django_db


def _date(jours_avant):
    return timezone.localdate() - timedelta(days=jours_avant)


@pytest.fixture
def article():
    return ArticleFactory(prix_unitaire_moyen="500.00")


@pytest.fixture
def magasin():
    return MagasinFactory()


class TestRecalculerStockTheorique:
    def test_aucun_mouvement_ne_cree_rien(self):
        assert recalculer_stock_theorique() == []
        assert not StockTheorique.objects.exists()

    def test_quantite_theorique_cumule_entrees_et_sorties(self, article, magasin):
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.ENTREE,
            quantite="200", date_mouvement=_date(50),
        )
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.SORTIE,
            quantite="50", date_mouvement=_date(10),
        )

        recalculer_stock_theorique()

        stock = StockTheorique.objects.get(article=article, magasin=magasin)
        assert stock.quantite_theorique == Decimal("150.00")

    def test_valeur_theorique_utilise_le_prix_unitaire_moyen_de_larticle(self, article, magasin):
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.ENTREE,
            quantite="200", date_mouvement=_date(1),
        )

        recalculer_stock_theorique()

        stock = StockTheorique.objects.get(article=article, magasin=magasin)
        assert stock.valeur_theorique == Decimal("200") * Decimal("500.00")

    def test_consommation_moyenne_ne_compte_que_les_sorties_dans_la_fenetre(self, article, magasin):
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.ENTREE,
            quantite="200", date_mouvement=_date(95),
        )
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.SORTIE,
            quantite="50", date_mouvement=_date(95),
        )  # hors fenêtre (> 90 jours) : compte dans le stock mais pas dans la consommation
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.SORTIE,
            quantite="90", date_mouvement=_date(10),
        )  # dans la fenêtre

        recalculer_stock_theorique()

        stock = StockTheorique.objects.get(article=article, magasin=magasin)
        assert stock.quantite_theorique == Decimal("60.00")  # 200 - 50 - 90
        assert stock.consommation_moyenne_journaliere == Decimal("1.0000")  # 90 / 90 jours
        assert stock.couverture_jours == Decimal("60.00")  # 60 / 1

    def test_couverture_jours_est_none_si_consommation_nulle(self, article, magasin):
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.ENTREE,
            quantite="100", date_mouvement=_date(1),
        )

        recalculer_stock_theorique()

        stock = StockTheorique.objects.get(article=article, magasin=magasin)
        assert stock.consommation_moyenne_journaliere == Decimal("0")
        assert stock.couverture_jours is None

    def test_quantite_theorique_peut_devenir_negative(self, article, magasin):
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.ENTREE,
            quantite="10", date_mouvement=_date(5),
        )
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.SORTIE,
            quantite="30", date_mouvement=_date(1),
        )

        recalculer_stock_theorique()

        stock = StockTheorique.objects.get(article=article, magasin=magasin)
        assert stock.quantite_theorique == Decimal("-20.00")
        assert stock.est_stock_negatif is True

    def test_derniere_entree_et_derniere_sortie_sont_les_dates_maximales(self, article, magasin):
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.ENTREE,
            quantite="10", date_mouvement=_date(20),
        )
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.ENTREE,
            quantite="10", date_mouvement=_date(5),
        )
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.SORTIE,
            quantite="5", date_mouvement=_date(15),
        )
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.SORTIE,
            quantite="5", date_mouvement=_date(2),
        )

        recalculer_stock_theorique()

        stock = StockTheorique.objects.get(article=article, magasin=magasin)
        assert stock.derniere_entree_le == _date(5)
        assert stock.derniere_sortie_le == _date(2)

    def test_filtre_par_magasin_ids_ne_recalcule_que_le_perimetre(self, article):
        magasin_1 = MagasinFactory()
        magasin_2 = MagasinFactory()
        MouvementStockFactory(
            article=article, magasin=magasin_1, type_mouvement=TypeMouvement.ENTREE,
            quantite="10", date_mouvement=_date(1),
        )
        MouvementStockFactory(
            article=article, magasin=magasin_2, type_mouvement=TypeMouvement.ENTREE,
            quantite="20", date_mouvement=_date(1),
        )

        resultats = recalculer_stock_theorique(magasin_ids=[magasin_1.id])

        assert len(resultats) == 1
        assert StockTheorique.objects.count() == 1
        assert StockTheorique.objects.get().magasin_id == magasin_1.id

    def test_filtre_par_article_ids_ne_recalcule_que_le_perimetre(self, magasin):
        article_1 = ArticleFactory()
        article_2 = ArticleFactory()
        MouvementStockFactory(
            article=article_1, magasin=magasin, type_mouvement=TypeMouvement.ENTREE,
            quantite="10", date_mouvement=_date(1),
        )
        MouvementStockFactory(
            article=article_2, magasin=magasin, type_mouvement=TypeMouvement.ENTREE,
            quantite="20", date_mouvement=_date(1),
        )

        resultats = recalculer_stock_theorique(article_ids=[article_1.id])

        assert len(resultats) == 1
        assert StockTheorique.objects.get().article_id == article_1.id

    def test_appels_successifs_mettent_a_jour_sans_dupliquer(self, article, magasin):
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.ENTREE,
            quantite="10", date_mouvement=_date(1),
        )
        recalculer_stock_theorique()

        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.ENTREE,
            quantite="5", date_mouvement=_date(1),
        )
        recalculer_stock_theorique()

        assert StockTheorique.objects.count() == 1
        assert StockTheorique.objects.get().quantite_theorique == Decimal("15.00")
