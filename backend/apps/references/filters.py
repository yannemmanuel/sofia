import django_filters as filters

from .models import Article, Magasin, ParametreStock


class MagasinFilter(filters.FilterSet):
    class Meta:
        model = Magasin
        fields = {"region": ["exact"], "type_magasin": ["exact"], "actif": ["exact"]}


class ArticleFilter(filters.FilterSet):
    class Meta:
        model = Article
        fields = {"categorie": ["exact"], "actif": ["exact"]}


class ParametreStockFilter(filters.FilterSet):
    class Meta:
        model = ParametreStock
        fields = {"magasin": ["exact"], "article": ["exact"], "actif": ["exact"]}
