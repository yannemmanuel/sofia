"""Tests API (DRF) de l'authentification JWT, du profil courant (`/comptes/me/`) et de la gestion
des comptes (`UtilisateurViewSet`, réservée au profil Direction). `EstDirection.has_permission`
est déjà testée unitairement dans `apps/core/tests/test_permissions.py` ; on vérifie ici son
câblage effectif sur un vrai endpoint HTTP, dans le même esprit que
`TestPerimetreMagasinIntegrationAPI`.
"""
import pytest

from apps.accounts.models import Role, Utilisateur
from tests.factories import MOT_DE_PASSE_DEFAUT, UtilisateurFactory

pytestmark = pytest.mark.django_db

URL_TOKEN = "/api/v1/auth/token/"
URL_ME = "/api/v1/comptes/me/"
URL_UTILISATEURS = "/api/v1/comptes/utilisateurs/"


class TestLoginJWT:
    def test_identifiants_valides_renvoie_les_jetons(self, api_client, magasinier):
        reponse = api_client.post(URL_TOKEN, {"username": magasinier.username, "password": MOT_DE_PASSE_DEFAUT})

        assert reponse.status_code == 200
        assert "access" in reponse.data
        assert "refresh" in reponse.data

    def test_mauvais_mot_de_passe_est_refuse(self, api_client, magasinier):
        reponse = api_client.post(URL_TOKEN, {"username": magasinier.username, "password": "mauvais-mot-de-passe"})

        assert reponse.status_code == 401

    def test_utilisateur_inexistant_est_refuse(self, api_client):
        reponse = api_client.post(URL_TOKEN, {"username": "inconnu", "password": "peu-importe"})

        assert reponse.status_code == 401

    def test_utilisateur_inactif_est_refuse(self, api_client, magasinier):
        magasinier.is_active = False
        magasinier.save()

        reponse = api_client.post(URL_TOKEN, {"username": magasinier.username, "password": MOT_DE_PASSE_DEFAUT})

        assert reponse.status_code == 401


class TestMeView:
    def test_profil_authentifie_renvoie_les_informations_attendues(self, client_magasinier, magasinier, magasin):
        reponse = client_magasinier.get(URL_ME)

        assert reponse.status_code == 200
        assert reponse.data["username"] == magasinier.username
        assert reponse.data["role"] == Role.MAGASINIER
        assert reponse.data["magasins"] == [magasin.code]

    def test_anonyme_est_refuse(self, api_client):
        reponse = api_client.get(URL_ME)

        assert reponse.status_code == 401

    def test_direction_a_is_staff_vrai(self, client_direction):
        reponse = client_direction.get(URL_ME)

        assert reponse.data["is_staff"] is True

    def test_magasinier_a_is_staff_faux(self, client_magasinier):
        reponse = client_magasinier.get(URL_ME)

        assert reponse.data["is_staff"] is False


class TestUtilisateurViewSetAcces:
    def test_direction_peut_lister(self, client_direction):
        reponse = client_direction.get(URL_UTILISATEURS)

        assert reponse.status_code == 200

    def test_magasinier_ne_peut_pas_lister(self, client_magasinier):
        reponse = client_magasinier.get(URL_UTILISATEURS)

        assert reponse.status_code == 403

    def test_responsable_ne_peut_pas_lister(self, client_responsable):
        reponse = client_responsable.get(URL_UTILISATEURS)

        assert reponse.status_code == 403

    def test_anonyme_est_refuse(self, api_client):
        reponse = api_client.get(URL_UTILISATEURS)

        assert reponse.status_code == 401


class TestUtilisateurViewSetCreation:
    def _payload(self, **overrides):
        payload = {
            "username": "nouveau.magasinier",
            "first_name": "Nouveau",
            "last_name": "Magasinier",
            "email": "nouveau@example.com",
            "password": "UnMotDePasseSolide2024!",
            "role": Role.MAGASINIER,
        }
        payload.update(overrides)
        return payload

    def test_direction_peut_creer_un_utilisateur(self, client_direction):
        reponse = client_direction.post(URL_UTILISATEURS, self._payload())

        assert reponse.status_code == 201
        utilisateur = Utilisateur.objects.get(username="nouveau.magasinier")
        assert utilisateur.check_password("UnMotDePasseSolide2024!")
        assert "password" not in reponse.data

    def test_mot_de_passe_faible_est_rejete(self, client_direction):
        reponse = client_direction.post(URL_UTILISATEURS, self._payload(password="12345"))

        assert reponse.status_code == 400
        assert not Utilisateur.objects.filter(username="nouveau.magasinier").exists()

    def test_non_direction_ne_peut_pas_creer(self, client_magasinier):
        reponse = client_magasinier.post(URL_UTILISATEURS, self._payload())

        assert reponse.status_code == 403
        assert not Utilisateur.objects.filter(username="nouveau.magasinier").exists()

    def test_matricule_duplique_est_rejete(self, client_direction):
        UtilisateurFactory(matricule="MAT-001")

        reponse = client_direction.post(URL_UTILISATEURS, self._payload(matricule="MAT-001"))

        assert reponse.status_code == 400
