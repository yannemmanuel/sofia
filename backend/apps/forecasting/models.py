from django.db import models

from apps.core.models import TimeStampedModel


class MethodePrevision(models.TextChoices):
    MOYENNE_MOBILE = "MOYENNE_MOBILE", "Moyenne mobile"
    HOLT = "HOLT", "Lissage exponentiel (Holt, tendance amortie)"


class PrevisionConsommation(TimeStampedModel):
    """Prévision de consommation et besoin futur pour un couple (article, magasin), calculée à
    partir de l'historique hebdomadaire des sorties (`MouvementStock`) reconstitué sur jusqu'à
    52 semaines.

    Recalculée par une tâche planifiée (contrairement au stock théorique, la prévision n'a pas
    besoin d'être recalculée à chaque import : sa valeur est dans la tendance de moyen terme, pas
    l'instantané) : une ligne courante par couple, jamais éditée manuellement.
    """

    article = models.ForeignKey("references.Article", on_delete=models.CASCADE, related_name="previsions")
    magasin = models.ForeignKey("references.Magasin", on_delete=models.CASCADE, related_name="previsions")
    methode = models.CharField(max_length=20, choices=MethodePrevision.choices)
    horizon_jours = models.PositiveIntegerField(default=30)
    nb_semaines_historique = models.PositiveIntegerField(default=0)

    consommation_prevue_totale = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    consommation_prevue_journaliere = models.DecimalField(max_digits=14, decimal_places=4, default=0)
    stock_projete_fin_horizon = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    besoin_complementaire = models.DecimalField(max_digits=16, decimal_places=2, default=0)

    class Meta:
        verbose_name = "Prévision de consommation"
        unique_together = [("article", "magasin")]
        ordering = ["-besoin_complementaire"]
        indexes = [models.Index(fields=["magasin", "article"])]

    def __str__(self):
        return f"{self.article.code_article} @ {self.magasin.code} : besoin={self.besoin_complementaire}"
