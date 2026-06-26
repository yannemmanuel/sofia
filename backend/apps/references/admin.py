from django.contrib import admin

from .models import Article, CategorieArticle, Fournisseur, Magasin, ParametreStock


@admin.register(Magasin)
class MagasinAdmin(admin.ModelAdmin):
    list_display = ["code", "nom", "region", "type_magasin", "responsable", "actif"]
    list_filter = ["region", "type_magasin", "actif"]
    search_fields = ["code", "nom"]


@admin.register(CategorieArticle)
class CategorieArticleAdmin(admin.ModelAdmin):
    list_display = ["code", "libelle"]
    search_fields = ["code", "libelle"]


@admin.register(Fournisseur)
class FournisseurAdmin(admin.ModelAdmin):
    list_display = ["code", "raison_sociale", "telephone", "actif"]
    search_fields = ["code", "raison_sociale"]


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ["code_article", "designation", "categorie", "unite_mesure", "prix_unitaire_moyen", "actif"]
    list_filter = ["categorie", "actif"]
    search_fields = ["code_article", "designation"]


@admin.register(ParametreStock)
class ParametreStockAdmin(admin.ModelAdmin):
    list_display = ["article", "magasin", "seuil_min", "seuil_max", "delai_approvisionnement_jours", "actif"]
    list_filter = ["magasin", "actif"]
    search_fields = ["article__code_article", "magasin__code"]
