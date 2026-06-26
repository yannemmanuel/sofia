"""Tests du moteur de prévision. `_prevoir_consommation_hebdomadaire` est testée comme fonction
pure (aucun accès base de données) sur ses trois branches (historique court, historique long mais
nul, historique long et non nul) ; `calculer_previsions` est testée en intégration (DB) pour la
reconstitution de la série hebdomadaire depuis `MouvementStock` et le calcul du besoin
complémentaire. On s'y limite à un historique tenant sur une seule semaine pour rester
déterministe : HOLT n'est jamais déclenché sous le seuil `NB_SEMAINES_MIN_POUR_HOLT`, donc la
prévision se réduit à une moyenne mobile triviale (calculable à la main)."""
from datetime import timedelta
from decimal import Decimal

import pandas as pd
import pytest
from django.utils import timezone

from apps.data_imports.models import TypeMouvement
from apps.forecasting.models import MethodePrevision, PrevisionConsommation
from apps.forecasting.services import (
    NB_SEMAINES_MIN_POUR_HOLT,
    _prevoir_consommation_hebdomadaire,
    calculer_previsions,
)
from tests.factories import ArticleFactory, MagasinFactory, MouvementStockFactory, StockTheoriqueFactory


def _date(jours_avant):
    return timezone.localdate() - timedelta(days=jours_avant)


def _serie(valeurs):
    index = pd.date_range(start="2024-01-01", periods=len(valeurs), freq="7D")
    return pd.Series(valeurs, index=index)


class TestPrevoirConsommationHebdomadaire:
    def test_historique_court_utilise_la_moyenne_mobile(self):
        methode, prevision = _prevoir_consommation_hebdomadaire(_serie([10, 20, 30]))

        assert methode == MethodePrevision.MOYENNE_MOBILE
        assert prevision == pytest.approx(20.0)

    def test_juste_sous_le_seuil_holt_utilise_la_moyenne_mobile(self):
        serie = _serie([10.0] * (NB_SEMAINES_MIN_POUR_HOLT - 1))

        methode, prevision = _prevoir_consommation_hebdomadaire(serie)

        assert methode == MethodePrevision.MOYENNE_MOBILE
        assert prevision == pytest.approx(10.0)

    def test_historique_long_mais_totalement_nul_utilise_la_moyenne_mobile(self):
        serie = _serie([0.0] * NB_SEMAINES_MIN_POUR_HOLT)

        methode, prevision = _prevoir_consommation_hebdomadaire(serie)

        assert methode == MethodePrevision.MOYENNE_MOBILE
        assert prevision == 0.0

    def test_historique_suffisant_et_non_nul_retourne_une_prevision_plausible(self):
        serie = _serie([10.0, 12.0, 9.0, 11.0, 10.0, 13.0, 8.0, 12.0, 10.0, 11.0])

        methode, prevision = _prevoir_consommation_hebdomadaire(serie)

        # Holt peut échouer numériquement et replier sur la moyenne mobile : on ne fige pas la
        # méthode retenue, seulement la plausibilité du résultat (positif, du même ordre de grandeur).
        assert methode in (MethodePrevision.HOLT, MethodePrevision.MOYENNE_MOBILE)
        assert 0.0 <= prevision < 50.0


@pytest.fixture
def article():
    return ArticleFactory()


@pytest.fixture
def magasin():
    return MagasinFactory()


@pytest.mark.django_db
class TestCalculerPrevisions:
    def test_aucun_mouvement_ne_cree_rien(self):
        assert calculer_previsions() == []
        assert not PrevisionConsommation.objects.exists()

    def test_seuls_les_mouvements_sortants_alimentent_la_serie(self, article, magasin):
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.ENTREE,
            quantite="100", date_mouvement=_date(0),
        )

        assert calculer_previsions() == []
        assert not PrevisionConsommation.objects.exists()

    def test_historique_dune_semaine_utilise_la_moyenne_mobile_sur_un_seul_point(self, article, magasin):
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.SORTIE,
            quantite="70", date_mouvement=_date(0),
        )

        previsions = calculer_previsions()

        assert len(previsions) == 1
        prevision = previsions[0]
        assert prevision.methode == MethodePrevision.MOYENNE_MOBILE
        assert prevision.nb_semaines_historique == 1
        assert prevision.horizon_jours == 30
        assert prevision.consommation_prevue_totale == Decimal("350.00")  # 70/semaine * 5 semaines (30j)
        assert prevision.consommation_prevue_journaliere == Decimal("10.0000")  # 70 / 7

    def test_besoin_complementaire_est_positif_si_le_stock_actuel_ne_couvre_pas_lhorizon(self, article, magasin):
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.SORTIE,
            quantite="70", date_mouvement=_date(0),
        )
        StockTheoriqueFactory(article=article, magasin=magasin, quantite_theorique="300.00")

        prevision = calculer_previsions()[0]

        assert prevision.stock_projete_fin_horizon == Decimal("-50.00")  # 300 - 350
        assert prevision.besoin_complementaire == Decimal("50.00")

    def test_besoin_complementaire_est_nul_si_le_stock_actuel_couvre_lhorizon(self, article, magasin):
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.SORTIE,
            quantite="70", date_mouvement=_date(0),
        )
        StockTheoriqueFactory(article=article, magasin=magasin, quantite_theorique="400.00")

        prevision = calculer_previsions()[0]

        assert prevision.stock_projete_fin_horizon == Decimal("50.00")  # 400 - 350
        assert prevision.besoin_complementaire == Decimal("0")

    def test_stock_projete_est_none_sans_stock_theorique_connu(self, article, magasin):
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.SORTIE,
            quantite="70", date_mouvement=_date(0),
        )

        prevision = calculer_previsions()[0]

        assert prevision.stock_projete_fin_horizon is None
        assert prevision.besoin_complementaire == Decimal("0")

    def test_horizon_jours_personnalise_change_la_consommation_prevue_totale(self, article, magasin):
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.SORTIE,
            quantite="70", date_mouvement=_date(0),
        )

        prevision = calculer_previsions(horizon_jours=14)[0]

        assert prevision.horizon_jours == 14
        assert prevision.consommation_prevue_totale == Decimal("140.00")  # 70/semaine * 2 semaines (14j)
        assert prevision.consommation_prevue_journaliere == Decimal("10.0000")  # inchangé : indépendant de l'horizon

    def test_filtre_par_magasin_ids_et_article_ids(self):
        magasin_1, magasin_2 = MagasinFactory(), MagasinFactory()
        article_1, article_2 = ArticleFactory(), ArticleFactory()
        MouvementStockFactory(
            article=article_1, magasin=magasin_1, type_mouvement=TypeMouvement.SORTIE,
            quantite="10", date_mouvement=_date(0),
        )
        MouvementStockFactory(
            article=article_2, magasin=magasin_2, type_mouvement=TypeMouvement.SORTIE,
            quantite="20", date_mouvement=_date(0),
        )

        resultats = calculer_previsions(magasin_ids=[magasin_1.id], article_ids=[article_1.id])

        assert len(resultats) == 1
        assert resultats[0].magasin_id == magasin_1.id
        assert resultats[0].article_id == article_1.id

    def test_appels_successifs_mettent_a_jour_sans_dupliquer(self, article, magasin):
        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.SORTIE,
            quantite="70", date_mouvement=_date(0),
        )
        calculer_previsions()

        MouvementStockFactory(
            article=article, magasin=magasin, type_mouvement=TypeMouvement.SORTIE,
            quantite="30", date_mouvement=_date(0),
        )
        calculer_previsions()

        assert PrevisionConsommation.objects.filter(article=article, magasin=magasin).count() == 1
        prevision = PrevisionConsommation.objects.get(article=article, magasin=magasin)
        assert prevision.consommation_prevue_totale == Decimal("500.00")  # (70+30)/semaine * 5 semaines
