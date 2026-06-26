from django.contrib import admin

from .models import ScoreApprovisionnement


@admin.register(ScoreApprovisionnement)
class ScoreApprovisionnementAdmin(admin.ModelAdmin):
    list_display = [
        "article", "magasin", "score_rupture", "niveau_rupture",
        "score_dormance", "niveau_dormance", "score_priorite", "niveau_priorite",
    ]
    list_filter = ["niveau_rupture", "niveau_dormance", "niveau_priorite", "magasin"]
    search_fields = ["article__code_article", "article__designation", "magasin__code"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
