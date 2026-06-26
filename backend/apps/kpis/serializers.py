from rest_framework import serializers

from .models import KPISnapshot


class KPISnapshotSerializer(serializers.ModelSerializer):
    magasin_code = serializers.CharField(source="magasin.code", read_only=True)
    magasin_nom = serializers.CharField(source="magasin.nom", read_only=True)

    class Meta:
        model = KPISnapshot
        fields = [
            "id", "magasin", "magasin_code", "magasin_nom", "date_snapshot",
            "nb_couples_suivis", "valeur_totale_stock", "couverture_moyenne_jours",
            "nb_ruptures", "nb_alertes_couverture", "nb_dormants", "nb_stocks_negatifs",
            "taux_rupture", "taux_dormance", "taux_stock_negatif",
        ]
