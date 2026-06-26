import django_filters as filters

from .models import StockTheorique


class StockTheoriqueFilter(filters.FilterSet):
    couverture_jours_max = filters.NumberFilter(field_name="couverture_jours", lookup_expr="lte")
    couverture_jours_min = filters.NumberFilter(field_name="couverture_jours", lookup_expr="gte")
    negatif = filters.BooleanFilter(method="filtrer_negatif")

    class Meta:
        model = StockTheorique
        fields = {"magasin": ["exact"], "article": ["exact"]}

    def filtrer_negatif(self, queryset, name, value):
        if value:
            return queryset.filter(quantite_theorique__lt=0)
        return queryset.filter(quantite_theorique__gte=0)
