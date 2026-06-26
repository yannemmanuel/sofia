from rest_framework import serializers

from .models import ScoreApprovisionnement


class ScoreApprovisionnementSerializer(serializers.ModelSerializer):
    article_code = serializers.CharField(source="article.code_article", read_only=True)
    article_designation = serializers.CharField(source="article.designation", read_only=True)
    magasin_code = serializers.CharField(source="magasin.code", read_only=True)
    magasin_nom = serializers.CharField(source="magasin.nom", read_only=True)

    class Meta:
        model = ScoreApprovisionnement
        fields = [
            "id", "article", "article_code", "article_designation",
            "magasin", "magasin_code", "magasin_nom",
            "score_rupture", "niveau_rupture",
            "score_dormance", "niveau_dormance",
            "score_priorite", "niveau_priorite",
            "modifie_le",
        ]
