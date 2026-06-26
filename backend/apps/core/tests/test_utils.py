from datetime import date

import pytest

from apps.core.models import NiveauRisque
from apps.core.utils import borner, classifier_niveau_risque, diviser_securise, jours_entre


class TestJoursEntre:
    def test_calcule_le_nombre_de_jours(self):
        assert jours_entre(date(2026, 1, 1), date(2026, 1, 11)) == 10

    def test_retourne_zero_si_date_debut_none(self):
        assert jours_entre(None, date(2026, 1, 1)) == 0

    def test_retourne_zero_si_date_fin_none(self):
        assert jours_entre(date(2026, 1, 1), None) == 0

    def test_jamais_negatif_si_date_fin_avant_date_debut(self):
        assert jours_entre(date(2026, 1, 11), date(2026, 1, 1)) == 0

    def test_meme_jour(self):
        assert jours_entre(date(2026, 1, 1), date(2026, 1, 1)) == 0


class TestDiviserSecurise:
    def test_division_normale(self):
        assert diviser_securise(10, 4) == 2.5

    def test_denominateur_zero_retourne_defaut(self):
        assert diviser_securise(10, 0) == 0.0

    def test_denominateur_zero_retourne_defaut_personnalise(self):
        assert diviser_securise(10, 0, defaut=-1.0) == -1.0

    def test_denominateur_none_retourne_defaut(self):
        assert diviser_securise(10, None) == 0.0


class TestBorner:
    def test_valeur_dans_intervalle_inchangee(self):
        assert borner(50) == 50

    def test_valeur_sous_le_minimum_est_relevee(self):
        assert borner(-10) == 0

    def test_valeur_au_dessus_du_maximum_est_abaissee(self):
        assert borner(150) == 100

    def test_bornes_personnalisees(self):
        assert borner(5, minimum=10, maximum=20) == 10
        assert borner(25, minimum=10, maximum=20) == 20
        assert borner(15, minimum=10, maximum=20) == 15


class TestClassifierNiveauRisque:
    @pytest.mark.parametrize(
        "score,niveau_attendu",
        [
            (0, NiveauRisque.FAIBLE),
            (24.99, NiveauRisque.FAIBLE),
            (25, NiveauRisque.MOYEN),
            (49.99, NiveauRisque.MOYEN),
            (50, NiveauRisque.ELEVE),
            (74.99, NiveauRisque.ELEVE),
            (75, NiveauRisque.CRITIQUE),
            (100, NiveauRisque.CRITIQUE),
        ],
    )
    def test_seuils_par_defaut(self, score, niveau_attendu):
        assert classifier_niveau_risque(score) == niveau_attendu

    def test_seuils_personnalises(self):
        assert classifier_niveau_risque(5, seuils=(10, 20, 30)) == NiveauRisque.FAIBLE
        assert classifier_niveau_risque(10, seuils=(10, 20, 30)) == NiveauRisque.MOYEN
        assert classifier_niveau_risque(20, seuils=(10, 20, 30)) == NiveauRisque.ELEVE
        assert classifier_niveau_risque(30, seuils=(10, 20, 30)) == NiveauRisque.CRITIQUE
