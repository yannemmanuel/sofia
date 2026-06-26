"""Tests d'intégration de `calculer_kpis_du_jour` (agrégation par magasin) et `synthetiser`
(agrégation multi-magasins à la date la plus récente). Les `StockTheorique` sources sont créées
directement via factory : ce service ne fait qu'agréger un état de stock déjà calculé,
indépendamment de la façon dont ce dernier a été obtenu (cf. `apps/stock/tests/test_services.py`
pour le recalcul lui-même)."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.kpis.models import KPISnapshot
from apps.kpis.services import calculer_kpis_du_jour, synthetiser
from tests.factories import KPISnapshotFactory, MagasinFactory, StockTheoriqueFactory

pytestmark = pytest.mark.django_db


def _date(jours_avant):
    return timezone.localdate() - timedelta(days=jours_avant)


class TestCalculerKpisDuJour:
    def test_aucun_stock_theorique_ne_cree_rien(self):
        assert calculer_kpis_du_jour() == []
        assert not KPISnapshot.objects.exists()

    def test_categorise_correctement_les_couples_article_magasin(self):
        magasin = MagasinFactory()
        StockTheoriqueFactory(  # rupture (quantité <= 0) + stock négatif (quantité < 0)
            magasin=magasin, quantite_theorique="-10", couverture_jours=None, derniere_sortie_le=_date(1)
        )
        StockTheoriqueFactory(  # rupture via couverture <= seuil critique (7j)
            magasin=magasin, quantite_theorique="50", couverture_jours="5.00", derniere_sortie_le=_date(1)
        )
        StockTheoriqueFactory(  # alerte couverture (entre 7 et 15j)
            magasin=magasin, quantite_theorique="50", couverture_jours="10.00", derniere_sortie_le=_date(1)
        )
        StockTheoriqueFactory(  # couverture confortable mais dormant (> 90j sans sortie)
            magasin=magasin, quantite_theorique="50", couverture_jours="100.00", derniere_sortie_le=_date(91)
        )
        StockTheoriqueFactory(  # sain : ni rupture, ni alerte, ni dormant
            magasin=magasin, quantite_theorique="50", couverture_jours="100.00", derniere_sortie_le=_date(1)
        )
        StockTheoriqueFactory(  # dormant car jamais sorti
            magasin=magasin, quantite_theorique="50", couverture_jours=None, derniere_sortie_le=None
        )

        resultats = calculer_kpis_du_jour()

        assert len(resultats) == 1
        snapshot = resultats[0]
        assert snapshot.nb_couples_suivis == 6
        assert snapshot.nb_ruptures == 2
        assert snapshot.nb_alertes_couverture == 1
        assert snapshot.nb_dormants == 2
        assert snapshot.nb_stocks_negatifs == 1

    def test_calcule_les_taux_a_partir_des_compteurs(self):
        magasin = MagasinFactory()
        StockTheoriqueFactory(
            magasin=magasin, quantite_theorique="-10", couverture_jours=None, derniere_sortie_le=_date(1)
        )
        StockTheoriqueFactory(
            magasin=magasin, quantite_theorique="50", couverture_jours="100.00", derniere_sortie_le=_date(1)
        )

        snapshot = calculer_kpis_du_jour()[0]

        assert snapshot.taux_rupture == Decimal("0.5")
        assert snapshot.taux_stock_negatif == Decimal("0.5")
        assert snapshot.taux_dormance == Decimal("0")

    def test_valeur_totale_stock_et_couverture_moyenne_sont_sommees_et_moyennees(self):
        magasin = MagasinFactory()
        StockTheoriqueFactory(
            magasin=magasin, valeur_theorique="1000.00", couverture_jours="10.00", derniere_sortie_le=_date(1)
        )
        StockTheoriqueFactory(
            magasin=magasin, valeur_theorique="2000.00", couverture_jours="30.00", derniere_sortie_le=_date(1)
        )

        snapshot = calculer_kpis_du_jour()[0]

        assert snapshot.valeur_totale_stock == Decimal("3000.00")
        assert snapshot.couverture_moyenne_jours == Decimal("20.00")

    def test_isole_les_compteurs_par_magasin(self):
        magasin_1 = MagasinFactory()
        magasin_2 = MagasinFactory()
        StockTheoriqueFactory(magasin=magasin_1, quantite_theorique="-10")
        StockTheoriqueFactory(
            magasin=magasin_2, quantite_theorique="50", couverture_jours="100.00", derniere_sortie_le=_date(1)
        )

        resultats = calculer_kpis_du_jour()

        par_magasin = {s.magasin_id: s for s in resultats}
        assert par_magasin[magasin_1.id].nb_ruptures == 1
        assert par_magasin[magasin_2.id].nb_ruptures == 0

    def test_filtre_par_magasin_ids(self):
        magasin_1 = MagasinFactory()
        magasin_2 = MagasinFactory()
        StockTheoriqueFactory(magasin=magasin_1, derniere_sortie_le=_date(1))
        StockTheoriqueFactory(magasin=magasin_2, derniere_sortie_le=_date(1))

        resultats = calculer_kpis_du_jour(magasin_ids=[magasin_1.id])

        assert len(resultats) == 1
        assert resultats[0].magasin_id == magasin_1.id

    def test_appel_repete_le_meme_jour_met_a_jour_sans_dupliquer(self):
        magasin = MagasinFactory()
        StockTheoriqueFactory(magasin=magasin, derniere_sortie_le=_date(1))
        calculer_kpis_du_jour()

        StockTheoriqueFactory(magasin=magasin, derniere_sortie_le=_date(1))
        calculer_kpis_du_jour()

        assert KPISnapshot.objects.filter(magasin=magasin).count() == 1
        assert KPISnapshot.objects.get(magasin=magasin).nb_couples_suivis == 2

    def test_date_snapshot_personnalisee(self):
        magasin = MagasinFactory()
        StockTheoriqueFactory(magasin=magasin, derniere_sortie_le=_date(1))
        date_passee = _date(5)

        calculer_kpis_du_jour(date_snapshot=date_passee)

        assert KPISnapshot.objects.get(magasin=magasin).date_snapshot == date_passee


class TestSynthetiser:
    def test_queryset_vide_retourne_none(self):
        assert synthetiser(KPISnapshot.objects.all()) is None

    def test_agrege_plusieurs_magasins_a_la_date_la_plus_recente(self):
        magasin_1 = MagasinFactory()
        magasin_2 = MagasinFactory()
        KPISnapshotFactory(
            magasin=magasin_1, date_snapshot=_date(0), nb_couples_suivis=10,
            valeur_totale_stock="1000.00", nb_ruptures=2, nb_dormants=1, nb_stocks_negatifs=0,
            nb_alertes_couverture=1, couverture_moyenne_jours="20.00",
        )
        KPISnapshotFactory(
            magasin=magasin_2, date_snapshot=_date(0), nb_couples_suivis=10,
            valeur_totale_stock="2000.00", nb_ruptures=3, nb_dormants=2, nb_stocks_negatifs=1,
            nb_alertes_couverture=0, couverture_moyenne_jours="40.00",
        )

        synthese = synthetiser(KPISnapshot.objects.all())

        assert synthese["nb_magasins"] == 2
        assert synthese["nb_couples_suivis"] == 20
        assert synthese["valeur_totale_stock"] == Decimal("3000.00")
        assert synthese["couverture_moyenne_jours"] == Decimal("30.00")
        assert synthese["nb_ruptures"] == 5
        assert synthese["taux_rupture"] == 0.25

    def test_ne_retient_que_la_date_la_plus_recente_du_queryset(self):
        magasin = MagasinFactory()
        KPISnapshotFactory(magasin=magasin, date_snapshot=_date(5), nb_couples_suivis=10, nb_ruptures=5)
        KPISnapshotFactory(magasin=magasin, date_snapshot=_date(0), nb_couples_suivis=4, nb_ruptures=1)

        synthese = synthetiser(KPISnapshot.objects.all())

        assert synthese["date_snapshot"] == _date(0)
        assert synthese["nb_couples_suivis"] == 4
        assert synthese["nb_ruptures"] == 1
