from rest_framework.routers import DefaultRouter

from .views import PrevisionConsommationViewSet

router = DefaultRouter()
router.register("previsions", PrevisionConsommationViewSet, basename="prevision-consommation")

urlpatterns = router.urls
