import pytest
from rest_framework.test import APIClient

from apps.accounts.models import Role
from tests.factories import MagasinFactory, UtilisateurFactory


@pytest.fixture(autouse=True)
def _media_root_isolee(settings, tmp_path):
    """Évite que les fichiers uploadés par les tests (ImportBatch.fichier) n'atterrissent dans
    le vrai dossier media/ du projet."""
    settings.MEDIA_ROOT = str(tmp_path)


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def magasin(db):
    return MagasinFactory()


@pytest.fixture
def autre_magasin(db):
    return MagasinFactory()


@pytest.fixture
def magasinier(db, magasin):
    return UtilisateurFactory(role=Role.MAGASINIER, magasins=[magasin])


@pytest.fixture
def responsable(db, magasin):
    return UtilisateurFactory(role=Role.RESPONSABLE, magasins=[magasin])


@pytest.fixture
def direction(db):
    return UtilisateurFactory(role=Role.DIRECTION)


def _client_pour(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def client_magasinier(magasinier):
    return _client_pour(magasinier)


@pytest.fixture
def client_responsable(responsable):
    return _client_pour(responsable)


@pytest.fixture
def client_direction(direction):
    return _client_pour(direction)
