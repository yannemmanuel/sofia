from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.permissions import PerimetreMagasinMixin

from .filters import KPISnapshotFilter
from .models import KPISnapshot
from .serializers import KPISnapshotSerializer
from .services import synthetiser


class KPISnapshotViewSet(PerimetreMagasinMixin, viewsets.ReadOnlyModelViewSet):
    """Consultation des indicateurs de pilotage historisés. Lecture seule : les snapshots ne
    sont produits que par `apps.kpis.services.calculer_kpis_du_jour` (pipeline post-import ou
    tâche planifiée), jamais saisis manuellement."""

    serializer_class = KPISnapshotSerializer
    filterset_class = KPISnapshotFilter
    ordering_fields = ["date_snapshot", "taux_rupture", "valeur_totale_stock"]
    magasin_lookup_field = "magasin"

    def get_queryset(self):
        queryset = KPISnapshot.objects.select_related("magasin").all()
        return self.filtrer_par_perimetre(queryset)

    @action(detail=False, methods=["get"], url_path="synthese")
    def synthese(self, request):
        """Agrégat (somme/moyenne) des indicateurs du périmètre de l'utilisateur à la date la
        plus récente disponible : vision globale sans parcourir magasin par magasin."""
        queryset = self.filter_queryset(self.get_queryset())
        return Response(synthetiser(queryset) or {})
