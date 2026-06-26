from rest_framework import viewsets

from apps.core.permissions import PerimetreMagasinMixin

from .filters import PrevisionConsommationFilter
from .models import PrevisionConsommation
from .serializers import PrevisionConsommationSerializer


class PrevisionConsommationViewSet(PerimetreMagasinMixin, viewsets.ReadOnlyModelViewSet):
    """Consultation des prévisions de consommation et besoins futurs. Lecture seule : les
    prévisions ne sont produites que par `apps.forecasting.services.calculer_previsions` (tâche
    planifiée), jamais saisies manuellement. Triées par défaut par besoin complémentaire
    décroissant pour servir directement une liste de travail d'approvisionnement prévisionnel."""

    serializer_class = PrevisionConsommationSerializer
    filterset_class = PrevisionConsommationFilter
    search_fields = ["article__code_article", "article__designation", "magasin__code"]
    ordering_fields = ["besoin_complementaire", "consommation_prevue_totale", "modifie_le"]
    magasin_lookup_field = "magasin"

    def get_queryset(self):
        queryset = PrevisionConsommation.objects.select_related("article", "magasin").all()
        return self.filtrer_par_perimetre(queryset)
