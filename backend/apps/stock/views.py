from rest_framework import viewsets

from apps.core.permissions import PerimetreMagasinMixin

from .filters import StockTheoriqueFilter
from .models import StockTheorique
from .serializers import StockTheoriqueSerializer


class StockTheoriqueViewSet(PerimetreMagasinMixin, viewsets.ReadOnlyModelViewSet):
    """Vue centralisée du stock théorique calculé. Lecture seule : l'état de stock n'est jamais
    saisi ni modifié manuellement via l'API, il est exclusivement reconstitué par
    `apps.stock.services.recalculer_stock_theorique` à partir des mouvements importés."""

    serializer_class = StockTheoriqueSerializer
    filterset_class = StockTheoriqueFilter
    search_fields = ["article__code_article", "article__designation", "magasin__code"]
    ordering_fields = ["quantite_theorique", "valeur_theorique", "couverture_jours", "modifie_le"]
    magasin_lookup_field = "magasin"

    def get_queryset(self):
        queryset = StockTheorique.objects.select_related("article", "magasin").all()
        return self.filtrer_par_perimetre(queryset)
