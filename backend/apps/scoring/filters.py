import django_filters as filters

from .models import ScoreApprovisionnement


class ScoreApprovisionnementFilter(filters.FilterSet):
    score_priorite_min = filters.NumberFilter(field_name="score_priorite", lookup_expr="gte")
    score_rupture_min = filters.NumberFilter(field_name="score_rupture", lookup_expr="gte")

    class Meta:
        model = ScoreApprovisionnement
        fields = {
            "magasin": ["exact"],
            "article": ["exact"],
            "niveau_rupture": ["exact"],
            "niveau_dormance": ["exact"],
            "niveau_priorite": ["exact"],
        }
