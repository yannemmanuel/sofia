from django.contrib import admin

from .models import KPISnapshot


@admin.register(KPISnapshot)
class KPISnapshotAdmin(admin.ModelAdmin):
    list_display = [
        "magasin", "date_snapshot", "nb_couples_suivis", "valeur_totale_stock",
        "taux_rupture", "taux_dormance", "taux_stock_negatif",
    ]
    list_filter = ["magasin"]
    date_hierarchy = "date_snapshot"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
