from django.utils import timezone
from django.db import models

from apps.core.models import TimeStampedModel


class KPISnapshot(TimeStampedModel):
    """Photographie quotidienne des indicateurs de pilotage du stock pour un magasin.

    Historise dans le temps ce que `apps.stock.StockTheorique` ne fait que représenter à
    l'instant présent : alimente les courbes de tendance des tableaux de bord. La vision
    nationale n'est pas stockée séparément : elle s'obtient par agrégation à la volée des
    snapshots de tous les magasins pour une même `date_snapshot` (cf. action `synthese` de
    `KPISnapshotViewSet`), ce qui évite une double comptabilité.

    Recalculé (update_or_create) à chaque exécution du pipeline post-import et/ou par une tâche
    planifiée quotidienne : une seule ligne par (magasin, date_snapshot).
    """

    magasin = models.ForeignKey("references.Magasin", on_delete=models.CASCADE, related_name="kpi_snapshots")
    date_snapshot = models.DateField(default=timezone.localdate)

    nb_couples_suivis = models.PositiveIntegerField(default=0)
    valeur_totale_stock = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    couverture_moyenne_jours = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    nb_ruptures = models.PositiveIntegerField(default=0)
    nb_alertes_couverture = models.PositiveIntegerField(default=0)
    nb_dormants = models.PositiveIntegerField(default=0)
    nb_stocks_negatifs = models.PositiveIntegerField(default=0)

    taux_rupture = models.DecimalField(max_digits=6, decimal_places=4, default=0)
    taux_dormance = models.DecimalField(max_digits=6, decimal_places=4, default=0)
    taux_stock_negatif = models.DecimalField(max_digits=6, decimal_places=4, default=0)

    class Meta:
        verbose_name = "Indicateur de stock (snapshot)"
        unique_together = [("magasin", "date_snapshot")]
        ordering = ["-date_snapshot"]
        indexes = [models.Index(fields=["magasin", "date_snapshot"])]

    def __str__(self):
        return f"{self.magasin.code} @ {self.date_snapshot}"
