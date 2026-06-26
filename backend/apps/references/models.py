from django.db import models

from apps.core.models import TimeStampedModel


class TypeMagasin(models.TextChoices):
    PRINCIPAL = "PRINCIPAL", "Magasin principal / central"
    REGIONAL = "REGIONAL", "Magasin régional"
    LOCAL = "LOCAL", "Magasin local / chantier"


class Magasin(TimeStampedModel):
    """Un point de stockage physique de la SODECI (entité de rattachement des mouvements)."""

    code = models.CharField(max_length=20, unique=True)
    nom = models.CharField(max_length=150)
    region = models.CharField(max_length=100, blank=True)
    type_magasin = models.CharField(max_length=20, choices=TypeMagasin.choices, default=TypeMagasin.LOCAL)
    adresse = models.CharField(max_length=255, blank=True)
    responsable = models.ForeignKey(
        "accounts.Utilisateur",
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name="magasins_diriges",
    )
    actif = models.BooleanField(default=True)

    class Meta:
        ordering = ["region", "nom"]

    def __str__(self):
        return f"{self.code} - {self.nom}"


class CategorieArticle(TimeStampedModel):
    """Famille/catégorie d'articles (ex. Robinetterie, Tuyauterie, EPI, Pièces de pompage...)."""

    code = models.CharField(max_length=20, unique=True)
    libelle = models.CharField(max_length=150)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name = "Catégorie d'article"
        verbose_name_plural = "Catégories d'article"
        ordering = ["libelle"]

    def __str__(self):
        return self.libelle


class Fournisseur(TimeStampedModel):
    code = models.CharField(max_length=20, unique=True)
    raison_sociale = models.CharField(max_length=200)
    contact_nom = models.CharField(max_length=150, blank=True)
    telephone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    actif = models.BooleanField(default=True)

    class Meta:
        ordering = ["raison_sociale"]

    def __str__(self):
        return self.raison_sociale


class Article(TimeStampedModel):
    """Référence article telle qu'identifiée dans le référentiel JADE (code article)."""

    code_article = models.CharField(max_length=30, unique=True)
    designation = models.CharField(max_length=255)
    categorie = models.ForeignKey(
        CategorieArticle, null=True, blank=True, on_delete=models.SET_NULL, related_name="articles"
    )
    unite_mesure = models.CharField(max_length=20, default="U")
    prix_unitaire_moyen = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    actif = models.BooleanField(default=True)

    class Meta:
        ordering = ["code_article"]
        indexes = [models.Index(fields=["code_article"])]

    def __str__(self):
        return f"{self.code_article} - {self.designation}"


class ParametreStock(TimeStampedModel):
    """Seuils de gestion (min/max) et délai d'approvisionnement pour un couple Article/Magasin.

    Ces paramètres ne proviennent généralement pas des exports JADE : ils sont saisis/ajustés par
    le Responsable Gestion Stocks et alimentent directement le scoring (rupture) et les alertes.
    """

    article = models.ForeignKey(Article, on_delete=models.CASCADE, related_name="parametres_stock")
    magasin = models.ForeignKey(Magasin, on_delete=models.CASCADE, related_name="parametres_stock")
    seuil_min = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    seuil_max = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    delai_approvisionnement_jours = models.PositiveIntegerField(default=15)
    actif = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Paramètre de stock"
        unique_together = [("article", "magasin")]

    def __str__(self):
        return f"{self.article.code_article} @ {self.magasin.code}"
