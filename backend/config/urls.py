from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)

api_v1_patterns = [
    path("auth/token/", TokenObtainPairView.as_view(), name="token-obtain-pair"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("auth/token/verify/", TokenVerifyView.as_view(), name="token-verify"),
    path("comptes/", include("apps.accounts.urls")),
    path("references/", include("apps.references.urls")),
    path("imports/", include("apps.data_imports.urls")),
    path("stock/", include("apps.stock.urls")),
    path("kpis/", include("apps.kpis.urls")),
    path("scoring/", include("apps.scoring.urls")),
    path("forecasting/", include("apps.forecasting.urls")),
    path("alerts/", include("apps.alerts.urls")),
    path("dashboards/", include("apps.dashboards.urls")),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1_patterns)),
]
