from datetime import date


def jours_entre(date_debut: date, date_fin: date) -> int:
    """Nombre de jours entiers entre deux dates (>= 0)."""
    if date_debut is None or date_fin is None:
        return 0
    return max((date_fin - date_debut).days, 0)


def diviser_securise(numerateur: float, denominateur: float, defaut: float = 0.0) -> float:
    """Division protégée contre la division par zéro, fréquente dans les calculs de KPI/scoring."""
    if not denominateur:
        return defaut
    return numerateur / denominateur


def borner(valeur: float, minimum: float = 0.0, maximum: float = 100.0) -> float:
    """Contraint une valeur (ex. un score) dans un intervalle [minimum, maximum]."""
    return max(minimum, min(maximum, valeur))


def classifier_niveau_risque(score, seuils=(25, 50, 75)):
    """Convertit un score numérique [0, 100] en palier `NiveauRisque` (FAIBLE/MOYEN/ELEVE/
    CRITIQUE) selon 3 seuils croissants. Partagé par le scoring et les alertes pour garantir une
    lecture homogène d'un module à l'autre (un score de 80 est "ELEVE" partout dans l'app)."""
    from apps.core.models import NiveauRisque

    bas, moyen, haut = seuils
    if score >= haut:
        return NiveauRisque.CRITIQUE
    if score >= moyen:
        return NiveauRisque.ELEVE
    if score >= bas:
        return NiveauRisque.MOYEN
    return NiveauRisque.FAIBLE
