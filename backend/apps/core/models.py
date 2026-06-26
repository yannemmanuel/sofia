from django.db import models


class TimeStampedModel(models.Model):
    """Modèle abstrait ajoutant la traçabilité temporelle de création/mise à jour."""

    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class NiveauRisque(models.TextChoices):
    """Échelle commune de criticité utilisée par le scoring et les alertes."""

    FAIBLE = "FAIBLE", "Faible"
    MOYEN = "MOYEN", "Moyen"
    ELEVE = "ELEVE", "Élevé"
    CRITIQUE = "CRITIQUE", "Critique"
