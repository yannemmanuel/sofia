from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.permissions import EstResponsableOuDirection, PerimetreMagasinMixin

from .filters import ImportBatchFilter, MouvementStockFilter
from .models import ImportBatch, MouvementStock
from .serializers import (
    ImportBatchCreateSerializer,
    ImportBatchSerializer,
    LigneRejeteeSerializer,
    MouvementStockSerializer,
)
from .services import traiter_import_mouvements


class ImportBatchViewSet(PerimetreMagasinMixin, mixins.CreateModelMixin, mixins.RetrieveModelMixin,
                          mixins.ListModelMixin, viewsets.GenericViewSet):
    """Dépôt et suivi des lots d'import. La création est ouverte à tout utilisateur authentifié
    (un Magasinier importe les mouvements de son magasin) ; le traitement est synchrone ou
    asynchrone (Celery) selon `settings.PIPELINE_RUN_ASYNC`.
    """

    filterset_class = ImportBatchFilter
    ordering_fields = ["cree_le", "statut"]
    throttle_scope = "import_upload"
    magasin_lookup_field = "magasin_cible"

    def get_queryset(self):
        queryset = ImportBatch.objects.select_related("utilisateur", "magasin_cible").all()
        return self.filtrer_par_perimetre(queryset)

    def get_serializer_class(self):
        if self.action == "create":
            return ImportBatchCreateSerializer
        return ImportBatchSerializer

    def perform_create(self, serializer):
        import_batch = serializer.save()
        traiter_import_mouvements(import_batch)
        serializer.instance.refresh_from_db()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        sortie = ImportBatchSerializer(serializer.instance, context=self.get_serializer_context())
        return Response(sortie.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="lignes-rejetees")
    def lignes_rejetees(self, request, pk=None):
        import_batch = self.get_object()
        page = self.paginate_queryset(import_batch.lignes_rejetees.all())
        serializer = LigneRejeteeSerializer(page, many=True)
        return self.get_paginated_response(serializer.data)


class MouvementStockViewSet(PerimetreMagasinMixin, viewsets.ReadOnlyModelViewSet):
    """Consultation centralisée des mouvements de stock importés (aucune création/modification
    manuelle : les mouvements proviennent exclusivement des imports JADE)."""

    serializer_class = MouvementStockSerializer
    filterset_class = MouvementStockFilter
    search_fields = ["reference_piece", "article__code_article", "article__designation"]
    ordering_fields = ["date_mouvement", "quantite"]
    magasin_lookup_field = "magasin"

    def get_queryset(self):
        queryset = MouvementStock.objects.select_related("article", "magasin", "fournisseur").all()
        return self.filtrer_par_perimetre(queryset)
