import django_filters as filters

from .models import Alerte, OUVERTS


class AlerteFilter(filters.FilterSet):
    ouvertes = filters.BooleanFilter(method="filtrer_ouvertes")

    class Meta:
        model = Alerte
        fields = {
            "type_alerte": ["exact"],
            "niveau": ["exact"],
            "statut": ["exact"],
            "magasin": ["exact"],
            "article": ["exact"],
        }

    def filtrer_ouvertes(self, queryset, name, value):
        if value:
            return queryset.filter(statut__in=OUVERTS)
        return queryset.exclude(statut__in=OUVERTS)
