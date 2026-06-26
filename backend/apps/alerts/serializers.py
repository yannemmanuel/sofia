from rest_framework import serializers

from .models import Alerte, StatutAlerte


class AlerteSerializer(serializers.ModelSerializer):
    article_code = serializers.CharField(source="article.code_article", read_only=True, default="")
    magasin_code = serializers.CharField(source="magasin.code", read_only=True, default="")
    traitee_par_nom = serializers.CharField(source="traitee_par.get_full_name", read_only=True, default="")

    class Meta:
        model = Alerte
        fields = [
            "id", "type_alerte", "niveau", "statut",
            "magasin", "magasin_code", "article", "article_code", "import_batch",
            "titre", "message", "valeur_declenchante",
            "cree_le", "modifie_le", "resolue_le",
            "traitee_par", "traitee_par_nom", "commentaire_traitement",
        ]


class TraitementAlerteSerializer(serializers.Serializer):
    statut = serializers.ChoiceField(choices=[StatutAlerte.EN_COURS, StatutAlerte.RESOLUE, StatutAlerte.IGNOREE])
    commentaire_traitement = serializers.CharField(required=False, allow_blank=True, default="")
