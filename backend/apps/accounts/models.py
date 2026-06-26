from django.contrib.auth.models import AbstractUser
from django.db import models


class Role(models.TextChoices):
    """Les 3 profils utilisateurs du système, alignés sur l'organisation SODECI/DTD.

    - MAGASINIER : niveau local, gère/consulte un ou plusieurs magasins précis.
    - RESPONSABLE : Sous-Direction Gestion Stocks, vision régionale/groupe de magasins.
    - DIRECTION : Direction Logistique & DTD, vision nationale + configuration système.
    """

    MAGASINIER = "MAGASINIER", "Magasinier"
    RESPONSABLE = "RESPONSABLE", "Responsable Gestion Stocks"
    DIRECTION = "DIRECTION", "Direction Logistique / DTD"


class Utilisateur(AbstractUser):
    """Utilisateur applicatif. Étend AbstractUser (conserve username/email/permissions Django)."""

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.MAGASINIER)
    matricule = models.CharField(max_length=30, unique=True, null=True, blank=True)
    telephone = models.CharField(max_length=20, blank=True)
    fonction = models.CharField(max_length=150, blank=True)
    magasins = models.ManyToManyField(
        "references.Magasin",
        related_name="utilisateurs",
        blank=True,
        help_text="Périmètre de magasins du Magasinier ou du Responsable. Ignoré pour le profil Direction (accès national).",
    )

    class Meta:
        verbose_name = "Utilisateur"
        verbose_name_plural = "Utilisateurs"
        ordering = ["last_name", "first_name"]

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"

    def save(self, *args, **kwargs):
        # Le profil Direction a, par construction, accès à l'admin Django (configuration système).
        if self.role == Role.DIRECTION:
            self.is_staff = True
        super().save(*args, **kwargs)

    @property
    def est_magasinier(self) -> bool:
        return self.role == Role.MAGASINIER

    @property
    def est_responsable(self) -> bool:
        return self.role == Role.RESPONSABLE

    @property
    def est_direction(self) -> bool:
        return self.role == Role.DIRECTION
