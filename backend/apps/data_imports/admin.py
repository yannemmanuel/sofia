from django.contrib import admin

from .models import ConfigurationImport, ImportBatch, LigneRejetee, MouvementStock


class LigneRejeteeInline(admin.TabularInline):
    model = LigneRejetee
    extra = 0
    can_delete = False
    readonly_fields = ["numero_ligne", "donnees_brutes", "message_erreur"]


@admin.register(ImportBatch)
class ImportBatchAdmin(admin.ModelAdmin):
    list_display = ["id", "type_import", "nom_fichier_original", "statut", "nb_lignes_importees", "nb_lignes_rejetees", "cree_le"]
    list_filter = ["type_import", "statut"]
    search_fields = ["nom_fichier_original"]
    readonly_fields = ["nb_lignes_total", "nb_lignes_importees", "nb_lignes_rejetees", "date_traitement"]
    inlines = [LigneRejeteeInline]


@admin.register(MouvementStock)
class MouvementStockAdmin(admin.ModelAdmin):
    list_display = ["id", "article", "magasin", "type_mouvement", "quantite", "date_mouvement"]
    list_filter = ["type_mouvement", "magasin"]
    search_fields = ["article__code_article", "reference_piece"]
    date_hierarchy = "date_mouvement"


@admin.register(ConfigurationImport)
class ConfigurationImportAdmin(admin.ModelAdmin):
    list_display = ["type_import", "separateur_csv", "encodage"]
