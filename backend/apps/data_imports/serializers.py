from django.conf import settings
from rest_framework import serializers

from .models import ImportBatch, LigneRejetee, MouvementStock
from .parsers import EXTENSIONS_AUTORISEES


class LigneRejeteeSerializer(serializers.ModelSerializer):
    class Meta:
        model = LigneRejetee
        fields = ["id", "numero_ligne", "donnees_brutes", "message_erreur"]


class ImportBatchSerializer(serializers.ModelSerializer):
    utilisateur_nom = serializers.CharField(source="utilisateur.get_full_name", read_only=True, default="")
    taux_rejet = serializers.FloatField(read_only=True)

    class Meta:
        model = ImportBatch
        fields = [
            "id", "type_import", "nom_fichier_original", "utilisateur", "utilisateur_nom",
            "magasin_cible", "statut", "cree_le", "date_traitement",
            "nb_lignes_total", "nb_lignes_importees", "nb_lignes_rejetees", "taux_rejet",
            "message_erreur",
        ]
        read_only_fields = [f for f in fields if f != "magasin_cible"]


class ImportBatchCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImportBatch
        fields = ["id", "type_import", "fichier", "magasin_cible"]

    def validate_fichier(self, fichier):
        extension = fichier.name.lower().rsplit(".", 1)[-1] if "." in fichier.name else ""
        if extension not in EXTENSIONS_AUTORISEES:
            raise serializers.ValidationError(
                f"Format non supporté ('.{extension}'). Formats acceptés : {', '.join(EXTENSIONS_AUTORISEES)}."
            )
        taille_max = settings.IMPORT_TAILLE_MAX_MO * 1024 * 1024
        if fichier.size > taille_max:
            raise serializers.ValidationError(
                f"Fichier trop volumineux ({fichier.size / 1024 / 1024:.1f} Mo). "
                f"Maximum autorisé : {settings.IMPORT_TAILLE_MAX_MO} Mo."
            )
        return fichier

    def create(self, validated_data):
        validated_data["nom_fichier_original"] = validated_data["fichier"].name
        validated_data["utilisateur"] = self.context["request"].user
        return super().create(validated_data)


class MouvementStockSerializer(serializers.ModelSerializer):
    article_code = serializers.CharField(source="article.code_article", read_only=True)
    article_designation = serializers.CharField(source="article.designation", read_only=True)
    magasin_code = serializers.CharField(source="magasin.code", read_only=True)
    fournisseur_nom = serializers.CharField(source="fournisseur.raison_sociale", read_only=True, default="")
    valeur_mouvement = serializers.DecimalField(max_digits=16, decimal_places=2, read_only=True)

    class Meta:
        model = MouvementStock
        fields = [
            "id", "article", "article_code", "article_designation", "magasin", "magasin_code",
            "fournisseur", "fournisseur_nom", "type_mouvement", "quantite", "valeur_unitaire",
            "valeur_mouvement", "date_mouvement", "reference_piece", "import_batch", "cree_le",
        ]
        read_only_fields = fields
