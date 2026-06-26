from django.db import models

from apps.core.models import NiveauRisque, TimeStampedModel


class ScoreApprovisionnement(TimeStampedModel):
    """Synthèse du risque de rupture, de la dormance et de la priorité de réapprovisionnement
    pour un couple (article, magasin).

    Recalculée par le pipeline post-import (périmètre impacté par le dernier import) et par une
    tâche planifiée quotidienne (périmètre complet, car la dormance progresse avec le temps même
    sans nouvel import) : une seule ligne courante par couple, jamais éditée manuellement —
    seul `apps.scoring.services.calculer_scores` écrit dans cette table.
    """

    article = models.ForeignKey("references.Article", on_delete=models.CASCADE, related_name="scores")
    magasin = models.ForeignKey("references.Magasin", on_delete=models.CASCADE, related_name="scores")

    score_rupture = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    niveau_rupture = models.CharField(max_length=10, choices=NiveauRisque.choices, default=NiveauRisque.FAIBLE)

    score_dormance = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    niveau_dormance = models.CharField(max_length=10, choices=NiveauRisque.choices, default=NiveauRisque.FAIBLE)

    score_priorite = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    niveau_priorite = models.CharField(max_length=10, choices=NiveauRisque.choices, default=NiveauRisque.FAIBLE)

    class Meta:
        verbose_name = "Score d'approvisionnement"
        unique_together = [("article", "magasin")]
        ordering = ["-score_priorite"]
        indexes = [
            models.Index(fields=["magasin", "article"]),
            models.Index(fields=["niveau_priorite"]),
        ]

    def __str__(self):
        return f"{self.article.code_article} @ {self.magasin.code} : priorité={self.score_priorite}"
