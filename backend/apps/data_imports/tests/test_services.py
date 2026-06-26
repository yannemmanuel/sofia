"""Tests d'intégration du pipeline d'import (`services.traiter_import_mouvements`), avec
PIPELINE_RUN_ASYNC=False (cf. config.settings.test) : le pipeline post-import s'exécute en
synchrone, ce qui permet de vérifier en une seule requête que tout l'enchaînement (import ->
stock théorique -> scoring -> alertes) fonctionne réellement, pas seulement chaque maillon isolé.
"""
from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.data_imports.models import ImportBatch, LigneRejetee, MouvementStock, StatutImport, TypeImport
from apps.data_imports.services import ReferentielCache, traiter_import_mouvements
from apps.references.models import Fournisseur
from apps.scoring.models import ScoreApprovisionnement
from apps.stock.models import StockTheorique
from tests.factories import ArticleFactory, ImportBatchFactory, MagasinFactory, UtilisateurFactory

pytestmark = pytest.mark.django_db


def _date(jours_avant):
    return (timezone.localdate() - timedelta(days=jours_avant)).strftime("%Y-%m-%d")


@pytest.fixture
def referentiel():
    magasin = MagasinFactory(code="MAG001")
    article_1 = ArticleFactory(code_article="ART0001", prix_unitaire_moyen="1000.00")
    article_2 = ArticleFactory(code_article="ART0002", prix_unitaire_moyen="500.00")
    return magasin, article_1, article_2


@pytest.fixture
def fichier_mixte(referentiel):
    """5 lignes valides (3 ART0001, 2 ART0002) + 2 lignes invalides (quantité, article inconnu)."""
    contenu = (
        "code_article;code_magasin;type_mouvement;quantite;date_mouvement;valeur_unitaire\n"
        f"ART0001;MAG001;ENTREE;100;{_date(30)};1000\n"
        f"ART0001;MAG001;SORTIE;20;{_date(20)};1000\n"
        f"ART0001;MAG001;SORTIE;15;{_date(10)};1000\n"
        f"ART0002;MAG001;ENTREE;50;{_date(25)};500\n"
        f"ART0002;MAG001;SORTIE;3;{_date(5)};500\n"
        f"ART0001;MAG001;SORTIE;XX;{_date(8)};1000\n"
        f"ART9999;MAG001;ENTREE;5;{_date(7)};1000\n"
    ).encode("utf-8")
    return SimpleUploadedFile("mouvements.csv", contenu, content_type="text/csv")


def _creer_batch(fichier, utilisateur=None):
    return ImportBatch.objects.create(
        type_import=TypeImport.MOUVEMENTS_STOCK,
        fichier=fichier,
        nom_fichier_original=fichier.name,
        utilisateur=utilisateur or UtilisateurFactory(),
    )


class TestTraiterImportMouvements:
    def test_import_partiel_compte_correctement_les_lignes(self, fichier_mixte):
        batch = _creer_batch(fichier_mixte)

        resultat = traiter_import_mouvements(batch)

        assert resultat.statut == StatutImport.PARTIEL
        assert resultat.nb_lignes_total == 7
        assert resultat.nb_lignes_importees == 5
        assert resultat.nb_lignes_rejetees == 2
        assert MouvementStock.objects.filter(import_batch=batch).count() == 5
        assert LigneRejetee.objects.filter(import_batch=batch).count() == 2

    def test_lignes_rejetees_ont_un_message_diagnostic(self, fichier_mixte):
        batch = _creer_batch(fichier_mixte)
        traiter_import_mouvements(batch)

        messages = list(LigneRejetee.objects.filter(import_batch=batch).values_list("message_erreur", flat=True))
        assert any("Quantité" in m for m in messages)
        assert any("Article absent" in m for m in messages)

    def test_import_entierement_valide_est_reussi(self, referentiel):
        contenu = (
            "code_article;code_magasin;type_mouvement;quantite;date_mouvement\n"
            f"ART0001;MAG001;ENTREE;10;{_date(1)}\n"
        ).encode("utf-8")
        fichier = SimpleUploadedFile("ok.csv", contenu, content_type="text/csv")
        batch = _creer_batch(fichier)

        resultat = traiter_import_mouvements(batch)

        assert resultat.statut == StatutImport.REUSSI
        assert resultat.nb_lignes_rejetees == 0

    def test_import_entierement_invalide_est_en_echec_sans_pipeline(self, referentiel):
        contenu = (
            "code_article;code_magasin;type_mouvement;quantite;date_mouvement\n"
            f"ART9999;MAG001;ENTREE;10;{_date(1)}\n"
        ).encode("utf-8")
        fichier = SimpleUploadedFile("invalide.csv", contenu, content_type="text/csv")
        batch = _creer_batch(fichier)

        resultat = traiter_import_mouvements(batch)

        assert resultat.statut == StatutImport.ECHEC
        assert resultat.message_erreur == "Aucune ligne valide n'a pu être importée."
        assert not StockTheorique.objects.exists()

    def test_extension_non_supportee_marque_echec_immediat(self):
        fichier = SimpleUploadedFile("mouvements.pdf", b"contenu", content_type="application/pdf")
        batch = _creer_batch(fichier)

        resultat = traiter_import_mouvements(batch)

        assert resultat.statut == StatutImport.ECHEC
        assert "Extension non supportée" in resultat.message_erreur

    def test_pipeline_post_import_recalcule_stock_et_scores(self, fichier_mixte):
        """PIPELINE_RUN_ASYNC=False en test : le pipeline tourne en synchrone, donc le stock
        théorique et les scores doivent déjà exister juste après l'appel, sans worker Celery."""
        batch = _creer_batch(fichier_mixte)
        traiter_import_mouvements(batch)

        stock_art1 = StockTheorique.objects.get(article__code_article="ART0001", magasin__code="MAG001")
        assert stock_art1.quantite_theorique == 65  # 100 - 20 - 15
        assert stock_art1.valeur_theorique == 65 * 1000

        stock_art2 = StockTheorique.objects.get(article__code_article="ART0002", magasin__code="MAG001")
        assert stock_art2.quantite_theorique == 47  # 50 - 3

        assert ScoreApprovisionnement.objects.filter(article__code_article="ART0001").exists()

    def test_import_sans_aucune_ligne_valide_ne_declenche_pas_le_pipeline(self, referentiel, mocker):
        spy = mocker.patch("apps.pipeline.tasks.executer_pipeline_post_import_task")
        contenu = (
            "code_article;code_magasin;type_mouvement;quantite;date_mouvement\n"
            f"ART9999;MAG001;ENTREE;10;{_date(1)}\n"
        ).encode("utf-8")
        fichier = SimpleUploadedFile("invalide.csv", contenu, content_type="text/csv")
        batch = _creer_batch(fichier)

        traiter_import_mouvements(batch)

        spy.assert_not_called()


class TestReferentielCache:
    def test_get_article_insensible_a_la_casse_et_aux_espaces(self, referentiel):
        cache = ReferentielCache()
        assert cache.get_article(" art0001 ") is not None
        assert cache.get_article("art0001").code_article == "ART0001"

    def test_get_article_inconnu_retourne_none(self, referentiel):
        cache = ReferentielCache()
        assert cache.get_article("INCONNU") is None

    def test_get_or_create_fournisseur_ne_cree_qu_une_fois(self, referentiel):
        cache = ReferentielCache()
        f1 = cache.get_or_create_fournisseur("FOUR01", "Acme")
        f2 = cache.get_or_create_fournisseur("four01", "Acme bis")

        assert f1.pk == f2.pk
        assert Fournisseur.objects.filter(code="FOUR01").count() == 1

    def test_get_or_create_fournisseur_utilise_le_code_si_libelle_absent(self, referentiel):
        cache = ReferentielCache()
        fournisseur = cache.get_or_create_fournisseur("FOUR02", None)
        assert fournisseur.raison_sociale == "FOUR02"
