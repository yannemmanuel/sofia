from rest_framework import serializers

from .models import Article, CategorieArticle, Fournisseur, Magasin, ParametreStock


class MagasinSerializer(serializers.ModelSerializer):
    responsable_nom = serializers.CharField(source="responsable.get_full_name", read_only=True, default="")

    class Meta:
        model = Magasin
        fields = [
            "id", "code", "nom", "region", "type_magasin", "adresse",
            "responsable", "responsable_nom", "actif", "cree_le",
        ]


class CategorieArticleSerializer(serializers.ModelSerializer):
    class Meta:
        model = CategorieArticle
        fields = ["id", "code", "libelle", "description"]


class FournisseurSerializer(serializers.ModelSerializer):
    class Meta:
        model = Fournisseur
        fields = ["id", "code", "raison_sociale", "contact_nom", "telephone", "email", "actif"]


class ArticleSerializer(serializers.ModelSerializer):
    categorie_libelle = serializers.CharField(source="categorie.libelle", read_only=True, default="")

    class Meta:
        model = Article
        fields = [
            "id", "code_article", "designation", "categorie", "categorie_libelle",
            "unite_mesure", "prix_unitaire_moyen", "actif", "cree_le", "modifie_le",
        ]


class ParametreStockSerializer(serializers.ModelSerializer):
    article_code = serializers.CharField(source="article.code_article", read_only=True)
    magasin_code = serializers.CharField(source="magasin.code", read_only=True)

    class Meta:
        model = ParametreStock
        fields = [
            "id", "article", "article_code", "magasin", "magasin_code",
            "seuil_min", "seuil_max", "delai_approvisionnement_jours", "actif",
        ]
