from rest_framework.routers import DefaultRouter

from .views import (
    ArticleViewSet,
    CategorieArticleViewSet,
    FournisseurViewSet,
    MagasinViewSet,
    ParametreStockViewSet,
)

router = DefaultRouter()
router.register("magasins", MagasinViewSet, basename="magasin")
router.register("categories", CategorieArticleViewSet, basename="categorie-article")
router.register("fournisseurs", FournisseurViewSet, basename="fournisseur")
router.register("articles", ArticleViewSet, basename="article")
router.register("parametres-stock", ParametreStockViewSet, basename="parametre-stock")

urlpatterns = router.urls
