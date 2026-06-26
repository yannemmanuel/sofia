from django.conf import settings
from django.db import models

from apps.core.models import NiveauRisque, TimeStampedModel


class TypeAlerte(models.TextChoices):
    RUPTURE = "RUPTURE", "Risque de rupture de stock"
    STOCK_NEGATIF = "STOCK_NEGATIF", "Stock théorique négatif (incohérence)"
    DORMANCE = "DORMANCE", "Stock dormant"
    BESOIN_PREVISIONNEL = "BESOIN_PREVISIONNEL", "Besoin futur non couvert (prévision)"
    QUALITE_IMPORT = "QUALITE_IMPORT", "Qualité de données d'import dégradée"


class StatutAlerte(models.TextChoices):
    NOUVELLE = "NOUVELLE", "Nouvelle"
    EN_COURS = "EN_COURS", "Prise en charge"
    RESOLUE = "RESOLUE", "Résolue"
    IGNOREE = "IGNOREE", "Ignorée"


OUVERTS = [StatutAlerte.NOUVELLE, StatutAlerte.EN_COURS]


class Alerte(TimeStampedModel):
    """Alerte automatique multiniveaux (sévérité `NiveauRisque`, portée par magasin) générée par
    `apps.alerts.services` à partir des signaux de stock, scoring, prévision et qualité d'import.

    Aucune création manuelle : seule la prise en charge (`statut`, `traitee_par`,
    `commentaire_traitement`) est éditable par les utilisateurs. Une alerte ouverte
    (NOUVELLE/EN_COURS) est mise à jour en place à chaque nouvelle détection du même problème
    (pas de doublon à chaque pipeline) et se clôture automatiquement dès que la condition
    disparaît, pour que la liste reflète l'état réel plutôt qu'un historique de notifications.

    `magasin`/`article` sont nullables : une alerte de qualité d'import (`QUALITE_IMPORT`) peut
    porter sur un lot couvrant plusieurs magasins, donc sans portée article/magasin précise.
    """

    type_alerte = models.CharField(max_length=30, choices=TypeAlerte.choices)
    niveau = models.CharField(max_length=10, choices=NiveauRisque.choices)
    statut = models.CharField(max_length=10, choices=StatutAlerte.choices, default=StatutAlerte.NOUVELLE)

    magasin = models.ForeignKey(
        "references.Magasin", null=True, blank=True, on_delete=models.CASCADE, related_name="alertes"
    )
    article = models.ForeignKey(
        "references.Article", null=True, blank=True, on_delete=models.CASCADE, related_name="alertes"
    )
    import_batch = models.ForeignKey(
        "data_imports.ImportBatch", null=True, blank=True, on_delete=models.CASCADE, related_name="alertes"
    )

    titre = models.CharField(max_length=255)
    message = models.TextField()
    valeur_declenchante = models.DecimalField(max_digits=16, decimal_places=4, null=True, blank=True)

    resolue_le = models.DateTimeField(null=True, blank=True)
    traitee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="alertes_traitees"
    )
    commentaire_traitement = models.TextField(blank=True)

    class Meta:
        verbose_name = "Alerte"
        ordering = ["-cree_le"]
        indexes = [
            models.Index(fields=["magasin", "statut"]),
            models.Index(fields=["type_alerte", "statut"]),
            models.Index(fields=["niveau"]),
        ]

    def __str__(self):
        return f"[{self.niveau}] {self.titre}"

    @property
    def est_ouverte(self) -> bool:
        return self.statut in OUVERTS
