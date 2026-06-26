from rest_framework.permissions import BasePermission, SAFE_METHODS


class EstDirection(BasePermission):
    """Autorise uniquement le profil Direction Logistique / DTD (vision stratégique, configuration)."""

    message = "Action réservée au profil Direction."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.est_direction)


class EstResponsableOuDirection(BasePermission):
    """Autorise les profils Responsable Sous-Direction Gestion Stocks et Direction."""

    message = "Action réservée aux profils Responsable ou Direction."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and (user.est_responsable or user.est_direction))


class LectureSeuleOuResponsable(BasePermission):
    """Lecture ouverte à tout utilisateur authentifié ; écriture réservée Responsable/Direction."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return bool(request.user and request.user.is_authenticated)
        user = request.user
        return bool(user and user.is_authenticated and (user.est_responsable or user.est_direction))


class PerimetreMagasinMixin:
    """Mixin de QuerySet : restreint les résultats aux magasins du périmètre de l'utilisateur.

    - Direction : aucune restriction (vision nationale).
    - Responsable : magasins de sa/ses région(s) de rattachement.
    - Magasinier : uniquement son/ses magasin(s) affecté(s).
    Le nom du champ de relation vers Magasin (direct ou via FK) est paramétré par
    `magasin_lookup_field` sur la vue (ex. "magasin", "magasin__id", "article__magasin").
    """

    magasin_lookup_field = "magasin"

    def filtrer_par_perimetre(self, queryset):
        user = self.request.user
        if user.est_direction:
            return queryset
        magasins_ids = list(user.magasins.values_list("id", flat=True))
        lookup = f"{self.magasin_lookup_field}__in"
        return queryset.filter(**{lookup: magasins_ids})


def obtenir_magasin_ids_perimetre(user):
    """Identifiants des magasins du périmètre de l'utilisateur, ou `None` pour le profil
    Direction (aucune restriction). Tandis que `PerimetreMagasinMixin.filtrer_par_perimetre` filtre
    directement un queryset, cette fonction sert les cas où l'on a besoin de la liste d'ids brute
    en entrée d'un service de calcul (ex. agrégation combinant plusieurs modèles)."""
    if user.est_direction:
        return None
    return list(user.magasins.values_list("id", flat=True))
