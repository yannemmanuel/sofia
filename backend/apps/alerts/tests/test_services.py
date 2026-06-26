"""Tests d'intégration du moteur d'alertes. Toutes les fonctions testées ici accèdent à la base
(détection à partir de `ScoreApprovisionnement`/`StockTheorique`/`PrevisionConsommation`, upsert et
résolution automatique d'`Alerte`) : pas de séparation pure/intégration comme pour le scoring.
Une attention particulière est portée à la non-régression du périmètre : une exécution scopée
(ex. déclenchée par un import sur un seul magasin) ne doit jamais résoudre par erreur une alerte
ouverte hors de ce périmètre, simplement parce qu'elle n'a pas été réévaluée dans cette exécution.
"""
from decimal import Decimal

import pytest

from apps.alerts.models import Alerte, StatutAlerte, TypeAlerte
from apps.alerts.services import (
    _detecter_ou_mettre_a_jour,
    _generer_alertes_besoin_previsionnel,
    _generer_alertes_dormance,
    _generer_alertes_rupture,
    _generer_alertes_stock_negatif,
    _resoudre_alertes_disparues,
    compter_par_niveau,
    generer_alerte_qualite_import,
    generer_alertes,
)
from apps.core.models import NiveauRisque
from tests.factories import (
    AlerteFactory,
    ArticleFactory,
    ImportBatchFactory,
    MagasinFactory,
    PrevisionConsommationFactory,
    ScoreApprovisionnementFactory,
    StockTheoriqueFactory,
)

pytestmark = pytest.mark.django_db


class TestDetecterOuMettreAJour:
    def test_premiere_detection_cree_une_alerte_nouvelle(self):
        magasin, article = MagasinFactory(), ArticleFactory()

        alerte = _detecter_ou_mettre_a_jour(
            TypeAlerte.RUPTURE, NiveauRisque.ELEVE, "Titre", "Message", Decimal("80.00"),
            magasin_id=magasin.id, article_id=article.id,
        )

        assert alerte.statut == StatutAlerte.NOUVELLE
        assert Alerte.objects.count() == 1

    def test_detection_repetee_met_a_jour_lalerte_ouverte_sans_dupliquer(self):
        magasin, article = MagasinFactory(), ArticleFactory()
        _detecter_ou_mettre_a_jour(
            TypeAlerte.RUPTURE, NiveauRisque.MOYEN, "Ancien titre", "Ancien message", Decimal("30.00"),
            magasin_id=magasin.id, article_id=article.id,
        )

        alerte = _detecter_ou_mettre_a_jour(
            TypeAlerte.RUPTURE, NiveauRisque.CRITIQUE, "Nouveau titre", "Nouveau message", Decimal("90.00"),
            magasin_id=magasin.id, article_id=article.id,
        )

        assert Alerte.objects.count() == 1
        assert alerte.niveau == NiveauRisque.CRITIQUE
        assert alerte.titre == "Nouveau titre"
        assert alerte.valeur_declenchante == Decimal("90.00")

    def test_ne_reutilise_pas_une_alerte_deja_resolue_pour_la_meme_identite(self):
        magasin, article = MagasinFactory(), ArticleFactory()
        ancienne = AlerteFactory(
            type_alerte=TypeAlerte.RUPTURE, magasin=magasin, article=article, statut=StatutAlerte.RESOLUE,
        )

        _detecter_ou_mettre_a_jour(
            TypeAlerte.RUPTURE, NiveauRisque.ELEVE, "Titre", "Message", Decimal("80.00"),
            magasin_id=magasin.id, article_id=article.id,
        )

        assert Alerte.objects.count() == 2
        ancienne.refresh_from_db()
        assert ancienne.statut == StatutAlerte.RESOLUE


class TestResoudreAlertesDisparues:
    def test_alerte_dont_la_cle_nest_plus_active_est_resolue(self):
        magasin, article = MagasinFactory(), ArticleFactory()
        alerte = AlerteFactory(type_alerte=TypeAlerte.RUPTURE, magasin=magasin, article=article)

        nb = _resoudre_alertes_disparues(TypeAlerte.RUPTURE, cles_actives=set())

        assert nb == 1
        alerte.refresh_from_db()
        assert alerte.statut == StatutAlerte.RESOLUE
        assert alerte.resolue_le is not None

    def test_alerte_dont_la_cle_reste_active_nest_pas_resolue(self):
        magasin, article = MagasinFactory(), ArticleFactory()
        alerte = AlerteFactory(type_alerte=TypeAlerte.RUPTURE, magasin=magasin, article=article)

        nb = _resoudre_alertes_disparues(TypeAlerte.RUPTURE, cles_actives={(magasin.id, article.id)})

        assert nb == 0
        alerte.refresh_from_db()
        assert alerte.statut == StatutAlerte.NOUVELLE

    def test_ignore_les_alertes_dun_autre_type(self):
        alerte_dormance = AlerteFactory(type_alerte=TypeAlerte.DORMANCE)

        nb = _resoudre_alertes_disparues(TypeAlerte.RUPTURE, cles_actives=set())

        assert nb == 0
        alerte_dormance.refresh_from_db()
        assert alerte_dormance.statut == StatutAlerte.NOUVELLE

    def test_une_alerte_hors_perimetre_nest_jamais_resolue_par_erreur(self):
        magasin_1, magasin_2 = MagasinFactory(), MagasinFactory()
        alerte_1 = AlerteFactory(type_alerte=TypeAlerte.RUPTURE, magasin=magasin_1)
        alerte_2 = AlerteFactory(type_alerte=TypeAlerte.RUPTURE, magasin=magasin_2)

        nb = _resoudre_alertes_disparues(TypeAlerte.RUPTURE, cles_actives=set(), magasin_ids=[magasin_1.id])

        assert nb == 1
        alerte_1.refresh_from_db()
        alerte_2.refresh_from_db()
        assert alerte_1.statut == StatutAlerte.RESOLUE
        assert alerte_2.statut == StatutAlerte.NOUVELLE  # hors périmètre : non réévaluée, donc non clôturée


class TestGenererAlertesRupture:
    def test_score_eleve_genere_une_alerte_rupture(self):
        score = ScoreApprovisionnementFactory(niveau_rupture=NiveauRisque.ELEVE, score_rupture=Decimal("60.00"))

        nb = _generer_alertes_rupture(magasin_ids=None, article_ids=None)

        assert nb == 1
        alerte = Alerte.objects.get(type_alerte=TypeAlerte.RUPTURE)
        assert alerte.niveau == NiveauRisque.ELEVE
        assert alerte.magasin_id == score.magasin_id
        assert alerte.article_id == score.article_id

    def test_score_faible_ne_genere_aucune_alerte(self):
        ScoreApprovisionnementFactory(niveau_rupture=NiveauRisque.FAIBLE)

        nb = _generer_alertes_rupture(magasin_ids=None, article_ids=None)

        assert nb == 0
        assert not Alerte.objects.exists()

    def test_alerte_se_resout_automatiquement_quand_le_score_redescend(self):
        score = ScoreApprovisionnementFactory(niveau_rupture=NiveauRisque.CRITIQUE)
        _generer_alertes_rupture(magasin_ids=None, article_ids=None)

        score.niveau_rupture = NiveauRisque.FAIBLE
        score.save()
        _generer_alertes_rupture(magasin_ids=None, article_ids=None)

        alerte = Alerte.objects.get(type_alerte=TypeAlerte.RUPTURE)
        assert alerte.statut == StatutAlerte.RESOLUE


class TestGenererAlertesStockNegatif:
    def test_stock_negatif_genere_une_alerte_critique(self):
        stock = StockTheoriqueFactory(quantite_theorique=Decimal("-10.00"))

        nb = _generer_alertes_stock_negatif(magasin_ids=None, article_ids=None)

        assert nb == 1
        alerte = Alerte.objects.get(type_alerte=TypeAlerte.STOCK_NEGATIF)
        assert alerte.niveau == NiveauRisque.CRITIQUE
        assert alerte.magasin_id == stock.magasin_id

    def test_stock_positif_ne_genere_aucune_alerte(self):
        StockTheoriqueFactory(quantite_theorique=Decimal("10.00"))

        nb = _generer_alertes_stock_negatif(magasin_ids=None, article_ids=None)

        assert nb == 0
        assert not Alerte.objects.exists()


class TestGenererAlertesDormance:
    def test_dormance_critique_genere_une_alerte(self):
        score = ScoreApprovisionnementFactory(niveau_dormance=NiveauRisque.CRITIQUE)

        nb = _generer_alertes_dormance(magasin_ids=None, article_ids=None)

        assert nb == 1
        alerte = Alerte.objects.get(type_alerte=TypeAlerte.DORMANCE)
        assert alerte.magasin_id == score.magasin_id

    def test_dormance_faible_ne_genere_aucune_alerte(self):
        ScoreApprovisionnementFactory(niveau_dormance=NiveauRisque.FAIBLE)

        nb = _generer_alertes_dormance(magasin_ids=None, article_ids=None)

        assert nb == 0


class TestGenererAlertesBesoinPrevisionnel:
    def test_besoin_nul_ne_genere_aucune_alerte(self):
        PrevisionConsommationFactory(
            besoin_complementaire=Decimal("0"), consommation_prevue_totale=Decimal("100.00"),
        )

        nb = _generer_alertes_besoin_previsionnel(magasin_ids=None, article_ids=None)

        assert nb == 0

    def test_besoin_egal_a_la_consommation_totale_est_critique(self):
        prevision = PrevisionConsommationFactory(
            besoin_complementaire=Decimal("100.00"), consommation_prevue_totale=Decimal("100.00"),
        )

        _generer_alertes_besoin_previsionnel(magasin_ids=None, article_ids=None)

        alerte = Alerte.objects.get(type_alerte=TypeAlerte.BESOIN_PREVISIONNEL)
        assert alerte.niveau == NiveauRisque.CRITIQUE
        assert alerte.magasin_id == prevision.magasin_id

    def test_besoin_partiel_est_classifie_selon_le_ratio(self):
        PrevisionConsommationFactory(
            besoin_complementaire=Decimal("30.00"), consommation_prevue_totale=Decimal("100.00"),
        )

        _generer_alertes_besoin_previsionnel(magasin_ids=None, article_ids=None)

        alerte = Alerte.objects.get(type_alerte=TypeAlerte.BESOIN_PREVISIONNEL)
        assert alerte.niveau == NiveauRisque.MOYEN  # ratio 30 % -> score 30 -> [25, 50) = MOYEN


class TestGenererAlerteQualiteImport:
    def test_taux_de_rejet_sous_le_seuil_ne_genere_aucune_alerte(self):
        batch = ImportBatchFactory(nb_lignes_total=100, nb_lignes_rejetees=5)  # 5 % == seuil par défaut

        assert generer_alerte_qualite_import(batch) is None
        assert not Alerte.objects.exists()

    def test_taux_de_rejet_modere_genere_une_alerte_de_niveau_eleve(self):
        batch = ImportBatchFactory(nb_lignes_total=100, nb_lignes_rejetees=10)  # 10 %

        alerte = generer_alerte_qualite_import(batch)

        assert alerte.niveau == NiveauRisque.ELEVE
        assert alerte.type_alerte == TypeAlerte.QUALITE_IMPORT
        assert alerte.import_batch_id == batch.id

    def test_taux_de_rejet_eleve_genere_une_alerte_critique(self):
        batch = ImportBatchFactory(nb_lignes_total=100, nb_lignes_rejetees=20)  # 20 %

        alerte = generer_alerte_qualite_import(batch)

        assert alerte.niveau == NiveauRisque.CRITIQUE

    def test_appel_repete_sur_le_meme_lot_met_a_jour_sans_dupliquer(self):
        batch = ImportBatchFactory(nb_lignes_total=100, nb_lignes_rejetees=10)
        generer_alerte_qualite_import(batch)

        generer_alerte_qualite_import(batch)

        assert Alerte.objects.filter(type_alerte=TypeAlerte.QUALITE_IMPORT, import_batch=batch).count() == 1


class TestCompterParNiveau:
    def test_compte_les_alertes_par_niveau_et_inclut_les_niveaux_absents_a_zero(self):
        AlerteFactory(niveau=NiveauRisque.CRITIQUE)
        AlerteFactory(niveau=NiveauRisque.CRITIQUE)
        AlerteFactory(niveau=NiveauRisque.ELEVE)

        compteurs = compter_par_niveau(Alerte.objects.all())

        assert compteurs[NiveauRisque.CRITIQUE] == 2
        assert compteurs[NiveauRisque.ELEVE] == 1
        assert compteurs[NiveauRisque.MOYEN] == 0
        assert compteurs[NiveauRisque.FAIBLE] == 0
        assert compteurs["total"] == 3


class TestGenererAlertesPerimetre:
    """Régression : une exécution scopée du pipeline ne doit jamais résoudre une alerte ouverte
    hors de son périmètre, même si la condition qui l'a déclenchée a réellement disparu — tant
    que ce périmètre n'a pas été réévalué, son statut doit rester inchangé."""

    def test_une_execution_a_perimetre_restreint_ne_resout_pas_les_alertes_hors_perimetre(self):
        magasin_1, magasin_2 = MagasinFactory(), MagasinFactory()
        score_1 = ScoreApprovisionnementFactory(magasin=magasin_1, niveau_rupture=NiveauRisque.CRITIQUE)
        ScoreApprovisionnementFactory(magasin=magasin_2, niveau_rupture=NiveauRisque.CRITIQUE)
        generer_alertes()  # périmètre complet : 2 alertes RUPTURE ouvertes

        # La rupture de magasin_1 disparaît, mais le pipeline n'est relancé que sur magasin_2.
        score_1.niveau_rupture = NiveauRisque.FAIBLE
        score_1.save()
        generer_alertes(magasin_ids=[magasin_2.id])

        alerte_1 = Alerte.objects.get(magasin=magasin_1, type_alerte=TypeAlerte.RUPTURE)
        alerte_2 = Alerte.objects.get(magasin=magasin_2, type_alerte=TypeAlerte.RUPTURE)
        assert alerte_1.statut == StatutAlerte.NOUVELLE  # hors périmètre : pas réévaluée, donc pas résolue
        assert alerte_2.statut == StatutAlerte.NOUVELLE  # toujours active : mise à jour, jamais résolue

        # Quand magasin_1 est enfin réintégré au périmètre d'une exécution, son alerte se résout.
        generer_alertes(magasin_ids=[magasin_1.id])
        alerte_1.refresh_from_db()
        assert alerte_1.statut == StatutAlerte.RESOLUE
