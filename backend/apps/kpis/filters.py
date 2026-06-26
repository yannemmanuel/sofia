import django_filters as filters

from .models import KPISnapshot


class KPISnapshotFilter(filters.FilterSet):
    date_debut = filters.DateFilter(field_name="date_snapshot", lookup_expr="gte")
    date_fin = filters.DateFilter(field_name="date_snapshot", lookup_expr="lte")

    class Meta:
        model = KPISnapshot
        fields = {"magasin": ["exact"]}
