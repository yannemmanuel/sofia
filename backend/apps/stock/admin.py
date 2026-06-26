from django.contrib import admin

from .models import StockTheorique


@admin.register(StockTheorique)
class StockTheoriqueAdmin(admin.ModelAdmin):
    list_display = [
        "article", "magasin", "quantite_theorique", "valeur_theorique",
        "couverture_jours", "derniere_sortie_le",
    ]
    list_filter = ["magasin"]
    search_fields = ["article__code_article", "article__designation", "magasin__code"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
