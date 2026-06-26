from rest_framework import viewsets

from apps.core.permissions import LectureSeuleOuResponsable, PerimetreMagasinMixin

from .filters import ArticleFilter, MagasinFilter, ParametreStockFilter
from .models import Article, CategorieArticle, Fournisseur, Magasin, ParametreStock
from .serializers import (
    ArticleSerializer,
    CategorieArticleSerializer,
    FournisseurSerializer,
    MagasinSerializer,
    ParametreStockSerializer,
)


class MagasinViewSet(PerimetreMagasinMixin, viewsets.ModelViewSet):
    """Référentiel des magasins. Un Magasinier ne voit que son périmètre ; Responsable/Direction voient plus large."""

    serializer_class = MagasinSerializer
    permission_classes = [LectureSeuleOuResponsable]
    filterset_class = MagasinFilter
    search_fields = ["code", "nom", "region"]
    magasin_lookup_field = "id"

    def get_queryset(self):
        return self.filtrer_par_perimetre(Magasin.objects.select_related("responsable").all())


class CategorieArticleViewSet(viewsets.ModelViewSet):
    queryset = CategorieArticle.objects.all()
    serializer_class = CategorieArticleSerializer
    permission_classes = [LectureSeuleOuResponsable]
    search_fields = ["code", "libelle"]


class FournisseurViewSet(viewsets.ModelViewSet):
    queryset = Fournisseur.objects.all()
    serializer_class = FournisseurSerializer
    permission_classes = [LectureSeuleOuResponsable]
    search_fields = ["code", "raison_sociale"]
    filterset_fields = ["actif"]


class ArticleViewSet(viewsets.ModelViewSet):
    queryset = Article.objects.select_related("categorie").all()
    serializer_class = ArticleSerializer
    permission_classes = [LectureSeuleOuResponsable]
    filterset_class = ArticleFilter
    search_fields = ["code_article", "designation"]
    ordering_fields = ["code_article", "prix_unitaire_moyen"]


class ParametreStockViewSet(viewsets.ModelViewSet):
    queryset = ParametreStock.objects.select_related("article", "magasin").all()
    serializer_class = ParametreStockSerializer
    permission_classes = [LectureSeuleOuResponsable]
    filterset_class = ParametreStockFilter
