from django.contrib import admin

from .models import Alerte


@admin.register(Alerte)
class AlerteAdmin(admin.ModelAdmin):
    list_display = ["titre", "type_alerte", "niveau", "statut", "magasin", "article", "cree_le"]
    list_filter = ["type_alerte", "niveau", "statut", "magasin"]
    search_fields = ["titre", "message", "article__code_article", "magasin__code"]
    readonly_fields = [
        "type_alerte", "niveau", "magasin", "article", "import_batch",
        "titre", "message", "valeur_declenchante", "cree_le", "modifie_le",
    ]

    def has_add_permission(self, request):
        return False
