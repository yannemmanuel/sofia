from rest_framework.routers import DefaultRouter
from django.urls import path

from .views import MeView, UtilisateurViewSet

router = DefaultRouter()
router.register("utilisateurs", UtilisateurViewSet, basename="utilisateur")

urlpatterns = [
    path("me/", MeView.as_view(), name="me"),
] + router.urls
