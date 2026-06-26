from django.contrib import admin

from .models import PrevisionConsommation


@admin.register(PrevisionConsommation)
class PrevisionConsommationAdmin(admin.ModelAdmin):
    list_display = [
        "article", "magasin", "methode", "consommation_prevue_totale",
        "stock_projete_fin_horizon", "besoin_complementaire",
    ]
    list_filter = ["methode", "magasin"]
    search_fields = ["article__code_article", "article__designation", "magasin__code"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
