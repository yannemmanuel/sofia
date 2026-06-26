import django_filters as filters

from .models import ImportBatch, MouvementStock


class ImportBatchFilter(filters.FilterSet):
    class Meta:
        model = ImportBatch
        fields = {"type_import": ["exact"], "statut": ["exact"], "magasin_cible": ["exact"]}


class MouvementStockFilter(filters.FilterSet):
    date_debut = filters.DateFilter(field_name="date_mouvement", lookup_expr="gte")
    date_fin = filters.DateFilter(field_name="date_mouvement", lookup_expr="lte")

    class Meta:
        model = MouvementStock
        fields = {
            "article": ["exact"],
            "magasin": ["exact"],
            "type_mouvement": ["exact"],
            "fournisseur": ["exact"],
        }
