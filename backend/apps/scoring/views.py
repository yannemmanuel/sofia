from rest_framework import viewsets

from apps.core.permissions import PerimetreMagasinMixin

from .filters import ScoreApprovisionnementFilter
from .models import ScoreApprovisionnement
from .serializers import ScoreApprovisionnementSerializer


class ScoreApprovisionnementViewSet(PerimetreMagasinMixin, viewsets.ReadOnlyModelViewSet):
    """Consultation du scoring intelligent (rupture, dormance, priorité de réapprovisionnement).
    Lecture seule : les scores ne sont produits que par `apps.scoring.services.calculer_scores`
    (pipeline post-import ou tâche planifiée), jamais saisis manuellement. Trié par défaut par
    priorité décroissante (cf. `Meta.ordering` du modèle) pour servir directement une liste de
    travail au Responsable Gestion Stocks."""

    serializer_class = ScoreApprovisionnementSerializer
    filterset_class = ScoreApprovisionnementFilter
    search_fields = ["article__code_article", "article__designation", "magasin__code"]
    ordering_fields = ["score_rupture", "score_dormance", "score_priorite", "modifie_le"]
    magasin_lookup_field = "magasin"

    def get_queryset(self):
        queryset = ScoreApprovisionnement.objects.select_related("article", "magasin").all()
        return self.filtrer_par_perimetre(queryset)
