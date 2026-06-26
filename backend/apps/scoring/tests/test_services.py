"""Tests du moteur de scoring. `_score_rupture`/`_score_dormance`/`_score_priorite` sont des
fonctions pures (aucun accès base de données) testées directement comme unités de calcul ;
`calculer_scores` est testé en intégration (DB) pour la résolution du périmètre et des délais
d'approvisionnement (`ParametreStock`)."""
from decimal import Decimal

import pytest

from apps.core.models import NiveauRisque
from apps.references.models import ParametreStock
from apps.scoring.models import ScoreApprovisionnement
from apps.scoring.services import (
    DELAI_APPROVISIONNEMENT_PAR_DEFAUT_JOURS,
    _score_dormance,
    _score_priorite,
    _score_rupture,
    calculer_scores,
)
from tests.factories import ArticleFactory, MagasinFactory, ParametreStockFactory, StockTheoriqueFactory

SEUIL_ALERTE_JOURS = 15
SEUIL_DORMANCE_JOURS = 90


class TestScoreRupture:
    def test_quantite_nulle_ou_negative_retourne_100(self):
        assert _score_rupture(Decimal("50"), Decimal("0"), 15, SEUIL_ALERTE_JOURS) == Decimal("100")
        assert _score_rupture(Decimal("50"), Decimal("-5"), 15, SEUIL_ALERTE_JOURS) == Decimal("100")

    def test_couverture_none_retourne_0(self):
        assert _score_rupture(None, Decimal("10"), 15, SEUIL_ALERTE_JOURS) == Decimal("0")

    def test_couverture_egale_au_delai_retourne_70(self):
        score = _score_rupture(Decimal("15"), Decimal("10"), 15, SEUIL_ALERTE_JOURS)
        assert score == Decimal("70")

    def test_couverture_nulle_avec_stock_positif_retourne_100(self):
        score = _score_rupture(Decimal("0"), Decimal("10"), 15, SEUIL_ALERTE_JOURS)
        assert score == Decimal("100")

    def test_deficit_partiel_entre_70_et_100(self):
        score = _score_rupture(Decimal("7.5"), Decimal("10"), 15, SEUIL_ALERTE_JOURS)
        assert score == Decimal("85")

    def test_couverture_superieure_au_delai_reduit_le_score(self):
        score = _score_rupture(Decimal("20"), Decimal("10"), 15, SEUIL_ALERTE_JOURS)
        assert score == Decimal("46.67")

    def test_couverture_au_dela_du_delai_plus_seuil_alerte_retourne_0(self):
        score = _score_rupture(Decimal("30"), Decimal("10"), 15, SEUIL_ALERTE_JOURS)
        assert score == Decimal("0")

    def test_couverture_tres_confortable_retourne_0(self):
        score = _score_rupture(Decimal("100"), Decimal("10"), 15, SEUIL_ALERTE_JOURS)
        assert score == Decimal("0")

    def test_score_jamais_hors_bornes_0_100(self):
        score = _score_rupture(Decimal("-50"), Decimal("10"), 15, SEUIL_ALERTE_JOURS)
        assert Decimal("0") <= score <= Decimal("100")


class TestScoreDormance:
    def test_quantite_nulle_ou_negative_retourne_0(self):
        assert _score_dormance(200, Decimal("0"), SEUIL_DORMANCE_JOURS) == Decimal("0")
        assert _score_dormance(200, Decimal("-5"), SEUIL_DORMANCE_JOURS) == Decimal("0")

    def test_jamais_sorti_avec_stock_positif_retourne_100(self):
        assert _score_dormance(None, Decimal("10"), SEUIL_DORMANCE_JOURS) == Decimal("100")

    def test_sortie_recente_retourne_un_score_faible(self):
        assert _score_dormance(0, Decimal("10"), SEUIL_DORMANCE_JOURS) == Decimal("0")

    def test_a_mi_chemin_du_seuil_retourne_50(self):
        assert _score_dormance(45, Decimal("10"), SEUIL_DORMANCE_JOURS) == Decimal("50")

    def test_au_seuil_retourne_100(self):
        assert _score_dormance(90, Decimal("10"), SEUIL_DORMANCE_JOURS) == Decimal("100")

    def test_au_dela_du_seuil_reste_borne_a_100(self):
        assert _score_dormance(365, Decimal("10"), SEUIL_DORMANCE_JOURS) == Decimal("100")


class TestScorePriorite:
    def test_rupture_totale_sans_dormance_reste_maximale(self):
        assert _score_priorite(Decimal("100"), Decimal("0")) == Decimal("100")

    def test_rupture_totale_avec_dormance_maximale_est_divisee_par_deux(self):
        assert _score_priorite(Decimal("100"), Decimal("100")) == Decimal("50")

    def test_dormance_partielle_attenue_proportionnellement(self):
        assert _score_priorite(Decimal("80"), Decimal("50")) == Decimal("60")

    def test_rupture_nulle_reste_nulle_quelle_que_soit_la_dormance(self):
        assert _score_priorite(Decimal("0"), Decimal("100")) == Decimal("0")


@pytest.mark.django_db
class TestCalculerScores:
    def test_aucun_stock_theorique_ne_cree_rien(self):
        assert calculer_scores() == []
        assert not ScoreApprovisionnement.objects.exists()

    def test_utilise_le_delai_par_defaut_si_aucun_parametre_stock(self):
        stock = StockTheoriqueFactory(quantite_theorique="10", couverture_jours="15.00", derniere_sortie_le=None)

        calculer_scores()

        score = ScoreApprovisionnement.objects.get(article=stock.article, magasin=stock.magasin)
        attendu = _score_rupture(Decimal("15.00"), Decimal("10"), DELAI_APPROVISIONNEMENT_PAR_DEFAUT_JOURS, SEUIL_ALERTE_JOURS)
        assert score.score_rupture == attendu

    def test_utilise_le_delai_personnalise_du_parametre_stock_actif(self):
        article = ArticleFactory()
        magasin = MagasinFactory()
        stock = StockTheoriqueFactory(
            article=article, magasin=magasin, quantite_theorique="10", couverture_jours="15.00",
            derniere_sortie_le=None,
        )
        ParametreStockFactory(article=article, magasin=magasin, delai_approvisionnement_jours=5, actif=True)

        calculer_scores()

        score = ScoreApprovisionnement.objects.get(article=article, magasin=magasin)
        # couverture (15) > délai personnalisé (5) : score nettement plus bas qu'avec le délai par défaut (15)
        assert score.score_rupture < _score_rupture(Decimal("15.00"), Decimal("10"), 15, SEUIL_ALERTE_JOURS) or \
            score.score_rupture == Decimal("0")

    def test_ignore_le_parametre_stock_inactif(self):
        article = ArticleFactory()
        magasin = MagasinFactory()
        StockTheoriqueFactory(
            article=article, magasin=magasin, quantite_theorique="10", couverture_jours="15.00",
            derniere_sortie_le=None,
        )
        ParametreStockFactory(article=article, magasin=magasin, delai_approvisionnement_jours=5, actif=False)

        calculer_scores()

        score = ScoreApprovisionnement.objects.get(article=article, magasin=magasin)
        attendu = _score_rupture(Decimal("15.00"), Decimal("10"), DELAI_APPROVISIONNEMENT_PAR_DEFAUT_JOURS, SEUIL_ALERTE_JOURS)
        assert score.score_rupture == attendu

    def test_classifie_le_niveau_de_risque_a_partir_du_score(self):
        StockTheoriqueFactory(quantite_theorique="0", couverture_jours=None, derniere_sortie_le=None)

        score = calculer_scores()[0]

        assert score.score_rupture == Decimal("100")
        assert score.niveau_rupture == NiveauRisque.CRITIQUE

    def test_filtre_par_magasin_ids_et_article_ids(self):
        magasin_1, magasin_2 = MagasinFactory(), MagasinFactory()
        article_1, article_2 = ArticleFactory(), ArticleFactory()
        StockTheoriqueFactory(article=article_1, magasin=magasin_1, derniere_sortie_le=None)
        StockTheoriqueFactory(article=article_2, magasin=magasin_2, derniere_sortie_le=None)

        resultats = calculer_scores(magasin_ids=[magasin_1.id], article_ids=[article_1.id])

        assert len(resultats) == 1
        assert resultats[0].magasin_id == magasin_1.id
        assert resultats[0].article_id == article_1.id

    def test_appels_successifs_mettent_a_jour_sans_dupliquer(self):
        stock = StockTheoriqueFactory(quantite_theorique="10", couverture_jours="50.00", derniere_sortie_le=None)
        calculer_scores()
        stock.couverture_jours = Decimal("5.00")
        stock.save()
        calculer_scores()

        assert ScoreApprovisionnement.objects.filter(article=stock.article, magasin=stock.magasin).count() == 1
        score = ScoreApprovisionnement.objects.get(article=stock.article, magasin=stock.magasin)
        assert score.score_rupture > Decimal("0")
