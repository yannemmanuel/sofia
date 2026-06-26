from rest_framework.routers import DefaultRouter

from .views import ImportBatchViewSet, MouvementStockViewSet

router = DefaultRouter()
router.register("lots", ImportBatchViewSet, basename="import-batch")
router.register("mouvements", MouvementStockViewSet, basename="mouvement-stock")

urlpatterns = router.urls
