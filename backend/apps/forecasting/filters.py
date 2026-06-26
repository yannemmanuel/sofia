import django_filters as filters

from .models import PrevisionConsommation


class PrevisionConsommationFilter(filters.FilterSet):
    besoin_complementaire_min = filters.NumberFilter(field_name="besoin_complementaire", lookup_expr="gte")
    avec_besoin = filters.BooleanFilter(method="filtrer_avec_besoin")

    class Meta:
        model = PrevisionConsommation
        fields = {"magasin": ["exact"], "article": ["exact"], "methode": ["exact"]}

    def filtrer_avec_besoin(self, queryset, name, value):
        if value:
            return queryset.filter(besoin_complementaire__gt=0)
        return queryset.filter(besoin_complementaire=0)
