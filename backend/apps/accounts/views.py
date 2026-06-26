from rest_framework import generics, viewsets
from rest_framework.permissions import IsAuthenticated

from apps.core.permissions import EstDirection

from .models import Utilisateur
from .serializers import MeSerializer, UtilisateurCreateSerializer, UtilisateurSerializer


class UtilisateurViewSet(viewsets.ModelViewSet):
    """Gestion des comptes utilisateurs. Réservée au profil Direction (administration du système)."""

    queryset = Utilisateur.objects.all().prefetch_related("magasins")
    permission_classes = [EstDirection]
    filterset_fields = ["role", "is_active"]
    search_fields = ["username", "first_name", "last_name", "matricule"]
    ordering_fields = ["last_name", "date_joined"]

    def get_serializer_class(self):
        if self.action == "create":
            return UtilisateurCreateSerializer
        return UtilisateurSerializer


class MeView(generics.RetrieveAPIView):
    """Profil de l'utilisateur connecté : sert à adapter le tableau de bord affiché côté front-end."""

    serializer_class = MeSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user
