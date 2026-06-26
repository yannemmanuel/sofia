from rest_framework import serializers

from .models import StockTheorique


class StockTheoriqueSerializer(serializers.ModelSerializer):
    article_code = serializers.CharField(source="article.code_article", read_only=True)
    article_designation = serializers.CharField(source="article.designation", read_only=True)
    magasin_code = serializers.CharField(source="magasin.code", read_only=True)
    magasin_nom = serializers.CharField(source="magasin.nom", read_only=True)
    jours_depuis_derniere_sortie = serializers.IntegerField(read_only=True)
    est_stock_negatif = serializers.BooleanField(read_only=True)

    class Meta:
        model = StockTheorique
        fields = [
            "id", "article", "article_code", "article_designation",
            "magasin", "magasin_code", "magasin_nom",
            "quantite_theorique", "valeur_theorique",
            "derniere_entree_le", "derniere_sortie_le",
            "consommation_moyenne_journaliere", "couverture_jours",
            "jours_depuis_derniere_sortie", "est_stock_negatif", "modifie_le",
        ]
