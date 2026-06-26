from django.urls import path

from .views import ClassementMagasinsView, SyntheseDashboardView, TendancesDashboardView

urlpatterns = [
    path("synthese/", SyntheseDashboardView.as_view(), name="dashboard-synthese"),
    path("classement-magasins/", ClassementMagasinsView.as_view(), name="dashboard-classement-magasins"),
    path("tendances/", TendancesDashboardView.as_view(), name="dashboard-tendances"),
]
