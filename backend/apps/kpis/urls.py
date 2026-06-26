from rest_framework.routers import DefaultRouter

from .views import KPISnapshotViewSet

router = DefaultRouter()
router.register("snapshots", KPISnapshotViewSet, basename="kpi-snapshot")

urlpatterns = router.urls
