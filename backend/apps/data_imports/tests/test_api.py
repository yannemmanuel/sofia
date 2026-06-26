"""Tests API (DRF) du dépôt et de la consultation des imports via de vraies requêtes HTTP
(`APIClient`), complémentaires à `test_services.py` qui appelle `traiter_import_mouvements`
directement : ici on vérifie le contrat HTTP (statuts, sérialisation, permissions, périmètre)
de `ImportBatchViewSet`.
"""
from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.data_imports.models import ImportBatch, StatutImport, TypeImport
from tests.factories import ArticleFactory, ImportBatchFactory

pytestmark = pytest.mark.django_db

URL_LOTS = "/api/v1/imports/lots/"


def _date(jours_avant):
    return (timezone.localdate() - timedelta(days=jours_avant)).strftime("%Y-%m-%d")


def _fichier_valide(magasin, article, nom="mouvements.csv"):
    contenu = (
        "code_article;code_magasin;type_mouvement;quantite;date_mouvement\n"
        f"{article.code_article};{magasin.code};ENTREE;10;{_date(1)}\n"
    ).encode("utf-8")
    return SimpleUploadedFile(nom, contenu, content_type="text/csv")


def _fichier_mixte(magasin, article, nom="mixte.csv"):
    """1 ligne valide + 1 ligne rejetée (type de mouvement inconnu)."""
    contenu = (
        "code_article;code_magasin;type_mouvement;quantite;date_mouvement\n"
        f"{article.code_article};{magasin.code};ENTREE;10;{_date(1)}\n"
        f"{article.code_article};{magasin.code};XX;5;{_date(2)}\n"
    ).encode("utf-8")
    return SimpleUploadedFile(nom, contenu, content_type="text/csv")


@pytest.fixture
def article(db):
    return ArticleFactory()


class TestImportBatchCreateAPI:
    def test_upload_multipart_cree_et_traite_immediatement(self, client_magasinier, magasin, article):
        reponse = client_magasinier.post(
            URL_LOTS,
            {
                "type_import": TypeImport.MOUVEMENTS_STOCK,
                "fichier": _fichier_valide(magasin, article),
                "magasin_cible": magasin.id,
            },
            format="multipart",
        )

        assert reponse.status_code == 201
        assert reponse.data["statut"] == StatutImport.REUSSI
        assert reponse.data["nb_lignes_importees"] == 1
        assert reponse.data["nb_lignes_rejetees"] == 0
        assert reponse.data["taux_rejet"] == 0.0
        assert ImportBatch.objects.count() == 1

    def test_upload_partiel_renvoie_le_taux_de_rejet(self, client_magasinier, magasin, article):
        reponse = client_magasinier.post(
            URL_LOTS,
            {"type_import": TypeImport.MOUVEMENTS_STOCK, "fichier": _fichier_mixte(magasin, article)},
            format="multipart",
        )

        assert reponse.status_code == 201
        assert reponse.data["statut"] == StatutImport.PARTIEL
        assert reponse.data["nb_lignes_total"] == 2
        assert reponse.data["nb_lignes_importees"] == 1
        assert reponse.data["nb_lignes_rejetees"] == 1
        assert reponse.data["taux_rejet"] == 0.5

    def test_upload_extension_non_supportee_est_rejete_en_validation(self, client_magasinier):
        fichier = SimpleUploadedFile("mouvements.pdf", b"contenu", content_type="application/pdf")

        reponse = client_magasinier.post(
            URL_LOTS, {"type_import": TypeImport.MOUVEMENTS_STOCK, "fichier": fichier}, format="multipart"
        )

        assert reponse.status_code == 400
        assert not ImportBatch.objects.exists()

    def test_upload_fichier_trop_volumineux_est_rejete(self, client_magasinier, magasin, article, settings):
        settings.IMPORT_TAILLE_MAX_MO = 0

        reponse = client_magasinier.post(
            URL_LOTS,
            {"type_import": TypeImport.MOUVEMENTS_STOCK, "fichier": _fichier_valide(magasin, article)},
            format="multipart",
        )

        assert reponse.status_code == 400
        assert not ImportBatch.objects.exists()

    def test_upload_anonyme_est_refuse(self, api_client, magasin, article):
        reponse = api_client.post(
            URL_LOTS,
            {"type_import": TypeImport.MOUVEMENTS_STOCK, "fichier": _fichier_valide(magasin, article)},
            format="multipart",
        )

        assert reponse.status_code == 401

    def test_utilisateur_authentifie_est_renseigne_automatiquement(self, client_magasinier, magasinier, magasin, article):
        reponse = client_magasinier.post(
            URL_LOTS,
            {"type_import": TypeImport.MOUVEMENTS_STOCK, "fichier": _fichier_valide(magasin, article)},
            format="multipart",
        )

        batch = ImportBatch.objects.get(pk=reponse.data["id"])
        assert batch.utilisateur_id == magasinier.id
        assert batch.nom_fichier_original == "mouvements.csv"


class TestImportBatchListeAPI:
    def test_magasinier_ne_voit_que_les_lots_de_son_magasin(self, client_magasinier, magasin, autre_magasin):
        ImportBatchFactory(magasin_cible=magasin)
        ImportBatchFactory(magasin_cible=autre_magasin)

        reponse = client_magasinier.get(URL_LOTS)

        assert reponse.status_code == 200
        assert reponse.data["count"] == 1

    def test_lot_sans_magasin_cible_est_invisible_hors_direction(self, client_magasinier):
        ImportBatchFactory(magasin_cible=None)

        reponse = client_magasinier.get(URL_LOTS)

        assert reponse.data["count"] == 0

    def test_direction_voit_tous_les_lots_y_compris_sans_magasin_cible(self, client_direction, magasin):
        ImportBatchFactory(magasin_cible=magasin)
        ImportBatchFactory(magasin_cible=None)

        reponse = client_direction.get(URL_LOTS)

        assert reponse.data["count"] == 2

    def test_anonyme_refuse(self, api_client):
        reponse = api_client.get(URL_LOTS)
        assert reponse.status_code == 401


class TestLignesRejeteesAction:
    def test_renvoie_les_lignes_rejetees_du_lot(self, client_magasinier, magasin, article):
        creation = client_magasinier.post(
            URL_LOTS,
            {
                "type_import": TypeImport.MOUVEMENTS_STOCK,
                "fichier": _fichier_mixte(magasin, article),
                "magasin_cible": magasin.id,
            },
            format="multipart",
        )
        batch_id = creation.data["id"]

        reponse = client_magasinier.get(f"{URL_LOTS}{batch_id}/lignes-rejetees/")

        assert reponse.status_code == 200
        assert reponse.data["count"] == 1
        assert "Type de mouvement" in reponse.data["results"][0]["message_erreur"]

    def test_hors_perimetre_renvoie_404(self, client_magasinier, autre_magasin):
        batch = ImportBatchFactory(magasin_cible=autre_magasin)

        reponse = client_magasinier.get(f"{URL_LOTS}{batch.id}/lignes-rejetees/")

        assert reponse.status_code == 404
