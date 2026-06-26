import pytest
from rest_framework.test import APIRequestFactory

from apps.core.permissions import (
    EstDirection,
    EstResponsableOuDirection,
    LectureSeuleOuResponsable,
    obtenir_magasin_ids_perimetre,
)
from tests.factories import StockTheoriqueFactory

pytestmark = pytest.mark.django_db

factory_requete = APIRequestFactory()


class TestEstDirection:
    def test_refuse_magasinier(self, magasinier):
        request = factory_requete.get("/")
        request.user = magasinier
        assert EstDirection().has_permission(request, None) is False

    def test_refuse_responsable(self, responsable):
        request = factory_requete.get("/")
        request.user = responsable
        assert EstDirection().has_permission(request, None) is False

    def test_autorise_direction(self, direction):
        request = factory_requete.get("/")
        request.user = direction
        assert EstDirection().has_permission(request, None) is True


class TestEstResponsableOuDirection:
    def test_refuse_magasinier(self, magasinier):
        request = factory_requete.get("/")
        request.user = magasinier
        assert EstResponsableOuDirection().has_permission(request, None) is False

    def test_autorise_responsable(self, responsable):
        request = factory_requete.get("/")
        request.user = responsable
        assert EstResponsableOuDirection().has_permission(request, None) is True

    def test_autorise_direction(self, direction):
        request = factory_requete.get("/")
        request.user = direction
        assert EstResponsableOuDirection().has_permission(request, None) is True


class TestLectureSeuleOuResponsable:
    def test_magasinier_peut_lire(self, magasinier):
        request = factory_requete.get("/")
        request.user = magasinier
        assert LectureSeuleOuResponsable().has_permission(request, None) is True

    def test_magasinier_ne_peut_pas_ecrire(self, magasinier):
        request = factory_requete.post("/")
        request.user = magasinier
        assert LectureSeuleOuResponsable().has_permission(request, None) is False

    def test_responsable_peut_ecrire(self, responsable):
        request = factory_requete.post("/")
        request.user = responsable
        assert LectureSeuleOuResponsable().has_permission(request, None) is True


class TestObtenirMagasinIdsPerimetre:
    def test_none_pour_direction(self, direction):
        assert obtenir_magasin_ids_perimetre(direction) is None

    def test_liste_ids_pour_magasinier(self, magasinier, magasin):
        assert obtenir_magasin_ids_perimetre(magasinier) == [magasin.id]

    def test_liste_vide_si_aucun_magasin_affecte(self, responsable):
        responsable.magasins.clear()
        assert obtenir_magasin_ids_perimetre(responsable) == []


@pytest.mark.django_db
class TestPerimetreMagasinIntegrationAPI:
    """Vérifie le filtrage par périmètre de bout en bout via un vrai endpoint DRF
    (`StockTheoriqueViewSet`), pas seulement la logique unitaire du mixin."""

    def test_magasinier_ne_voit_que_son_magasin(self, client_magasinier, magasin, autre_magasin):
        StockTheoriqueFactory(magasin=magasin)
        StockTheoriqueFactory(magasin=autre_magasin)

        reponse = client_magasinier.get("/api/v1/stock/theorique/")

        assert reponse.status_code == 200
        magasins_retournes = {ligne["magasin"] for ligne in reponse.data["results"]}
        assert magasins_retournes == {magasin.id}

    def test_responsable_ne_voit_que_son_perimetre(self, client_responsable, magasin, autre_magasin):
        StockTheoriqueFactory(magasin=magasin)
        StockTheoriqueFactory(magasin=autre_magasin)

        reponse = client_responsable.get("/api/v1/stock/theorique/")

        assert reponse.status_code == 200
        magasins_retournes = {ligne["magasin"] for ligne in reponse.data["results"]}
        assert magasins_retournes == {magasin.id}

    def test_direction_voit_tous_les_magasins(self, client_direction, magasin, autre_magasin):
        StockTheoriqueFactory(magasin=magasin)
        StockTheoriqueFactory(magasin=autre_magasin)

        reponse = client_direction.get("/api/v1/stock/theorique/")

        assert reponse.status_code == 200
        magasins_retournes = {ligne["magasin"] for ligne in reponse.data["results"]}
        assert magasins_retournes == {magasin.id, autre_magasin.id}

    def test_anonyme_refuse(self, api_client):
        reponse = api_client.get("/api/v1/stock/theorique/")
        assert reponse.status_code == 401
