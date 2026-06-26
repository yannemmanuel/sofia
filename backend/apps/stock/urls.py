from rest_framework.routers import DefaultRouter

from .views import StockTheoriqueViewSet

router = DefaultRouter()
router.register("theorique", StockTheoriqueViewSet, basename="stock-theorique")

urlpatterns = router.urls
