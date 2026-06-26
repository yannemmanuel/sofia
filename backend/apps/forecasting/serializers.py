from rest_framework import serializers

from .models import PrevisionConsommation


class PrevisionConsommationSerializer(serializers.ModelSerializer):
    article_code = serializers.CharField(source="article.code_article", read_only=True)
    article_designation = serializers.CharField(source="article.designation", read_only=True)
    magasin_code = serializers.CharField(source="magasin.code", read_only=True)
    magasin_nom = serializers.CharField(source="magasin.nom", read_only=True)

    class Meta:
        model = PrevisionConsommation
        fields = [
            "id", "article", "article_code", "article_designation",
            "magasin", "magasin_code", "magasin_nom",
            "methode", "horizon_jours", "nb_semaines_historique",
            "consommation_prevue_totale", "consommation_prevue_journaliere",
            "stock_projete_fin_horizon", "besoin_complementaire", "modifie_le",
        ]
