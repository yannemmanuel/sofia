"""Tests unitaires du modèle `Utilisateur` : propriétés de rôle et auto-élévation `is_staff`
pour le profil Direction appliquée dans `save()`."""
import pytest

from apps.accounts.models import Role
from tests.factories import UtilisateurFactory

pytestmark = pytest.mark.django_db


class TestProprietesRole:
    def test_est_magasinier(self):
        utilisateur = UtilisateurFactory(role=Role.MAGASINIER)

        assert utilisateur.est_magasinier is True
        assert utilisateur.est_responsable is False
        assert utilisateur.est_direction is False

    def test_est_responsable(self):
        utilisateur = UtilisateurFactory(role=Role.RESPONSABLE)

        assert utilisateur.est_responsable is True
        assert utilisateur.est_magasinier is False
        assert utilisateur.est_direction is False

    def test_est_direction(self):
        utilisateur = UtilisateurFactory(role=Role.DIRECTION)

        assert utilisateur.est_direction is True
        assert utilisateur.est_magasinier is False
        assert utilisateur.est_responsable is False


class TestAutoElevationIsStaff:
    def test_creation_direction_active_automatiquement_is_staff(self):
        utilisateur = UtilisateurFactory(role=Role.DIRECTION)

        assert utilisateur.is_staff is True

    def test_creation_magasinier_ne_modifie_pas_is_staff(self):
        utilisateur = UtilisateurFactory(role=Role.MAGASINIER)

        assert utilisateur.is_staff is False

    def test_promotion_vers_direction_active_is_staff_a_la_sauvegarde(self):
        utilisateur = UtilisateurFactory(role=Role.MAGASINIER)
        assert utilisateur.is_staff is False

        utilisateur.role = Role.DIRECTION
        utilisateur.save()

        utilisateur.refresh_from_db()
        assert utilisateur.is_staff is True

    def test_retrograder_depuis_direction_ne_retire_pas_is_staff(self):
        """Comportement actuel de `save()` : il n'existe pas de branche `else`, donc l'élévation
        est définitive une fois acquise, même après un changement de rôle ultérieur."""
        utilisateur = UtilisateurFactory(role=Role.DIRECTION)
        assert utilisateur.is_staff is True

        utilisateur.role = Role.MAGASINIER
        utilisateur.save()

        utilisateur.refresh_from_db()
        assert utilisateur.is_staff is True
