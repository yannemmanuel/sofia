from django.db.models import Case, IntegerField, When
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.models import NiveauRisque
from apps.core.permissions import PerimetreMagasinMixin

from .filters import AlerteFilter
from .models import Alerte, OUVERTS, StatutAlerte
from .serializers import AlerteSerializer, TraitementAlerteSerializer
from .services import compter_par_niveau

GRAVITE_RANG = Case(
    When(niveau=NiveauRisque.CRITIQUE, then=4),
    When(niveau=NiveauRisque.ELEVE, then=3),
    When(niveau=NiveauRisque.MOYEN, then=2),
    When(niveau=NiveauRisque.FAIBLE, then=1),
    default=0,
    output_field=IntegerField(),
)


class AlerteViewSet(PerimetreMagasinMixin, mixins.RetrieveModelMixin, mixins.ListModelMixin,
                     viewsets.GenericViewSet):
    """Consultation et prise en charge des alertes. Aucune création/édition libre via l'API :
    les alertes sont exclusivement générées par `apps.alerts.services`, seule leur prise en
    charge (action `traiter`) est ouverte aux utilisateurs de leur périmètre."""

    serializer_class = AlerteSerializer
    filterset_class = AlerteFilter
    search_fields = ["titre", "message", "article__code_article", "magasin__code"]
    ordering_fields = ["gravite_rang", "cree_le", "modifie_le"]
    ordering = ["-gravite_rang", "-cree_le"]
    magasin_lookup_field = "magasin"

    def get_queryset(self):
        queryset = Alerte.objects.select_related("magasin", "article", "traitee_par").annotate(
            gravite_rang=GRAVITE_RANG
        )
        return self.filtrer_par_perimetre(queryset)

    @action(detail=True, methods=["post"], url_path="traiter")
    def traiter(self, request, pk=None):
        alerte = self.get_object()
        serializer = TraitementAlerteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        alerte.statut = serializer.validated_data["statut"]
        alerte.commentaire_traitement = serializer.validated_data["commentaire_traitement"]
        alerte.traitee_par = request.user
        if alerte.statut == StatutAlerte.RESOLUE:
            alerte.resolue_le = timezone.now()
        alerte.save(update_fields=["statut", "commentaire_traitement", "traitee_par", "resolue_le", "modifie_le"])

        return Response(AlerteSerializer(alerte).data)

    @action(detail=False, methods=["get"], url_path="compteurs")
    def compteurs(self, request):
        """Nombre d'alertes ouvertes par niveau de sévérité, dans le périmètre de l'utilisateur
        (alimente les badges des tableaux de bord)."""
        queryset = self.filter_queryset(self.get_queryset()).filter(statut__in=OUVERTS)
        return Response(compter_par_niveau(queryset))
