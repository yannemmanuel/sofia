from django.utils import timezone
from django.db import models

from apps.core.models import TimeStampedModel
from apps.core.utils import jours_entre


class StockTheorique(TimeStampedModel):
    """État de stock calculé pour un couple (article, magasin), reconstitué à partir des
    mouvements importés (l'application ne gère pas le stock : elle le déduit des imports JADE).

    Une seule ligne "courante" par couple (article, magasin), recalculée par le pipeline après
    chaque import. L'historisation des indicateurs dans le temps est portée par `apps.kpis`.
    """

    article = models.ForeignKey("references.Article", on_delete=models.CASCADE, related_name="stocks_theoriques")
    magasin = models.ForeignKey("references.Magasin", on_delete=models.CASCADE, related_name="stocks_theoriques")
    quantite_theorique = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    valeur_theorique = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    derniere_entree_le = models.DateField(null=True, blank=True)
    derniere_sortie_le = models.DateField(null=True, blank=True)
    consommation_moyenne_journaliere = models.DecimalField(max_digits=14, decimal_places=4, default=0)
    couverture_jours = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    class Meta:
        verbose_name = "Stock théorique"
        unique_together = [("article", "magasin")]
        ordering = ["couverture_jours"]
        indexes = [models.Index(fields=["magasin", "article"])]

    def __str__(self):
        return f"{self.article.code_article} @ {self.magasin.code} = {self.quantite_theorique}"

    @property
    def jours_depuis_derniere_sortie(self):
        if self.derniere_sortie_le is None:
            return None
        return jours_entre(self.derniere_sortie_le, timezone.localdate())

    @property
    def est_stock_negatif(self) -> bool:
        """Un stock théorique négatif révèle une incohérence (historique JADE incomplet, etc.)."""
        return self.quantite_theorique < 0
