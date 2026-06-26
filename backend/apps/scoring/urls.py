from rest_framework.routers import DefaultRouter

from .views import ScoreApprovisionnementViewSet

router = DefaultRouter()
router.register("scores", ScoreApprovisionnementViewSet, basename="score-approvisionnement")

urlpatterns = router.urls
