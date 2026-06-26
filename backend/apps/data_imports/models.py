from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


def chemin_upload_import(instance, nom_fichier):
    horodatage = instance.cree_le.strftime("%Y%m%d_%H%M%S") if instance.cree_le else "nouveau"
    return f"{settings.IMPORTS_UPLOAD_SUBDIR}/{horodatage}_{nom_fichier}"


class TypeImport(models.TextChoices):
    MOUVEMENTS_STOCK = "MOUVEMENTS_STOCK", "Mouvements de stock"
    REFERENTIEL_ARTICLES = "REFERENTIEL_ARTICLES", "Référentiel articles"
    REFERENTIEL_MAGASINS = "REFERENTIEL_MAGASINS", "Référentiel magasins"


class StatutImport(models.TextChoices):
    EN_ATTENTE = "EN_ATTENTE", "En attente"
    EN_COURS = "EN_COURS", "En cours de traitement"
    REUSSI = "REUSSI", "Réussi"
    PARTIEL = "PARTIEL", "Réussi partiellement"
    ECHEC = "ECHEC", "Échec"


class ConfigurationImport(TimeStampedModel):
    """Paramétrage du mapping de colonnes par type d'import, sans nécessiter de déploiement.

    `mapping_colonnes` associe un champ canonique (ex. "quantite") à la liste des intitulés de
    colonnes acceptés dans les fichiers JADE (ex. ["Quantité", "QTE", "Qte Mvt"]).
    Si vide, le mapping par défaut codé dans `parsers.py` est utilisé.
    """

    type_import = models.CharField(max_length=30, choices=TypeImport.choices, unique=True)
    mapping_colonnes = models.JSONField(default=dict, blank=True)
    separateur_csv = models.CharField(max_length=5, default=";")
    encodage = models.CharField(max_length=20, default="utf-8")

    class Meta:
        verbose_name = "Configuration d'import"

    def __str__(self):
        return self.get_type_import_display()


class ImportBatch(TimeStampedModel):
    """Un lot d'import correspond à un dépôt de fichier Excel/CSV (un événement d'ingestion)."""

    type_import = models.CharField(max_length=30, choices=TypeImport.choices, default=TypeImport.MOUVEMENTS_STOCK)
    fichier = models.FileField(upload_to=chemin_upload_import)
    nom_fichier_original = models.CharField(max_length=255)
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="imports"
    )
    magasin_cible = models.ForeignKey(
        "references.Magasin", null=True, blank=True, on_delete=models.SET_NULL,
        help_text="Optionnel : si le fichier ne couvre qu'un seul magasin.",
    )
    statut = models.CharField(max_length=20, choices=StatutImport.choices, default=StatutImport.EN_ATTENTE)
    date_traitement = models.DateTimeField(null=True, blank=True)
    nb_lignes_total = models.PositiveIntegerField(default=0)
    nb_lignes_importees = models.PositiveIntegerField(default=0)
    nb_lignes_rejetees = models.PositiveIntegerField(default=0)
    message_erreur = models.TextField(blank=True)

    class Meta:
        verbose_name = "Lot d'import"
        ordering = ["-cree_le"]

    def __str__(self):
        return f"Import #{self.pk} ({self.get_type_import_display()}) - {self.statut}"

    @property
    def taux_rejet(self) -> float:
        if not self.nb_lignes_total:
            return 0.0
        return round(self.nb_lignes_rejetees / self.nb_lignes_total, 4)


class LigneRejetee(models.Model):
    """Ligne source rejetée lors d'un import, conservée pour diagnostic et amélioration de la qualité JADE."""

    import_batch = models.ForeignKey(ImportBatch, on_delete=models.CASCADE, related_name="lignes_rejetees")
    numero_ligne = models.PositiveIntegerField()
    donnees_brutes = models.JSONField()
    message_erreur = models.CharField(max_length=500)

    class Meta:
        verbose_name = "Ligne rejetée"
        ordering = ["numero_ligne"]

    def __str__(self):
        return f"Ligne {self.numero_ligne} - {self.message_erreur}"


class TypeMouvement(models.TextChoices):
    ENTREE = "ENTREE", "Entrée (approvisionnement)"
    SORTIE = "SORTIE", "Sortie (consommation)"
    TRANSFERT_ENTRANT = "TRANSFERT_ENTRANT", "Transfert entrant"
    TRANSFERT_SORTANT = "TRANSFERT_SORTANT", "Transfert sortant"
    AJUSTEMENT_POSITIF = "AJUSTEMENT_POSITIF", "Ajustement positif (inventaire)"
    AJUSTEMENT_NEGATIF = "AJUSTEMENT_NEGATIF", "Ajustement négatif (inventaire)"

    @classmethod
    def mouvements_entrants(cls):
        return {cls.ENTREE, cls.TRANSFERT_ENTRANT, cls.AJUSTEMENT_POSITIF}

    @classmethod
    def mouvements_sortants(cls):
        return {cls.SORTIE, cls.TRANSFERT_SORTANT, cls.AJUSTEMENT_NEGATIF}


class MouvementStock(models.Model):
    """Mouvement de stock unitaire, exclusivement issu d'un import de fichier JADE (Excel/CSV).

    Il n'existe pas de création manuelle de mouvement par l'application : celle-ci ne gère pas le
    stock, elle centralise et analyse les mouvements déjà opérés et tracés par ailleurs (JADE).
    """

    import_batch = models.ForeignKey(ImportBatch, on_delete=models.CASCADE, related_name="mouvements")
    article = models.ForeignKey("references.Article", on_delete=models.PROTECT, related_name="mouvements")
    magasin = models.ForeignKey("references.Magasin", on_delete=models.PROTECT, related_name="mouvements")
    fournisseur = models.ForeignKey(
        "references.Fournisseur", null=True, blank=True, on_delete=models.SET_NULL, related_name="mouvements"
    )
    type_mouvement = models.CharField(max_length=20, choices=TypeMouvement.choices)
    quantite = models.DecimalField(max_digits=14, decimal_places=2)
    valeur_unitaire = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    date_mouvement = models.DateField()
    reference_piece = models.CharField(max_length=100, blank=True)
    donnees_brutes = models.JSONField(default=dict, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Mouvement de stock"
        ordering = ["-date_mouvement", "-id"]
        indexes = [
            models.Index(fields=["article", "magasin", "date_mouvement"]),
            models.Index(fields=["type_mouvement"]),
            models.Index(fields=["date_mouvement"]),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(quantite__gt=0), name="mouvement_quantite_positive"),
        ]

    def __str__(self):
        return f"{self.type_mouvement} {self.quantite} {self.article.code_article} @ {self.magasin.code}"

    @property
    def quantite_signee(self):
        """Quantité signée (+ entrée / - sortie) utile pour les agrégations de stock théorique."""
        if self.type_mouvement in TypeMouvement.mouvements_entrants():
            return self.quantite
        return -self.quantite

    @property
    def valeur_mouvement(self):
        if self.valeur_unitaire is None:
            return None
        return self.quantite * self.valeur_unitaire
