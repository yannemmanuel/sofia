"""Factories factory-boy partagées par toute la suite de tests.

Centralisées ici (plutôt que dupliquées par app) car de nombreux tests traversent plusieurs
modèles (ex. scoring a besoin d'Article+Magasin+StockTheorique, alerts a besoin de tout ça plus
ScoreApprovisionnement/PrevisionConsommation).
"""
import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from apps.accounts.models import Role, Utilisateur
from apps.alerts.models import Alerte, TypeAlerte
from apps.core.models import NiveauRisque
from apps.data_imports.models import ImportBatch, MouvementStock, StatutImport, TypeImport, TypeMouvement
from apps.forecasting.models import MethodePrevision, PrevisionConsommation
from apps.kpis.models import KPISnapshot
from apps.references.models import Article, CategorieArticle, Fournisseur, Magasin, ParametreStock, TypeMagasin
from apps.scoring.models import ScoreApprovisionnement
from apps.stock.models import StockTheorique

MOT_DE_PASSE_DEFAUT = "MotDePasse2024!"


class MagasinFactory(DjangoModelFactory):
    class Meta:
        model = Magasin
        django_get_or_create = ("code",)

    code = factory.Sequence(lambda n: f"MAG{n:03d}")
    nom = factory.Sequence(lambda n: f"Magasin {n}")
    region = "Abidjan"
    type_magasin = TypeMagasin.LOCAL
    actif = True


class UtilisateurFactory(DjangoModelFactory):
    class Meta:
        model = Utilisateur
        django_get_or_create = ("username",)
        skip_postgeneration_save = True

    username = factory.Sequence(lambda n: f"utilisateur{n}")
    first_name = "Test"
    last_name = factory.Sequence(lambda n: f"Nom{n}")
    role = Role.MAGASINIER
    is_active = True

    @factory.post_generation
    def password(obj, create, extracted, **kwargs):
        obj.set_password(extracted or MOT_DE_PASSE_DEFAUT)
        if create:
            obj.save()

    @factory.post_generation
    def magasins(obj, create, extracted, **kwargs):
        if create and extracted:
            obj.magasins.set(extracted)


class CategorieArticleFactory(DjangoModelFactory):
    class Meta:
        model = CategorieArticle
        django_get_or_create = ("code",)

    code = factory.Sequence(lambda n: f"CAT{n:03d}")
    libelle = factory.Sequence(lambda n: f"Catégorie {n}")


class FournisseurFactory(DjangoModelFactory):
    class Meta:
        model = Fournisseur
        django_get_or_create = ("code",)

    code = factory.Sequence(lambda n: f"FOUR{n:03d}")
    raison_sociale = factory.Sequence(lambda n: f"Fournisseur {n}")


class ArticleFactory(DjangoModelFactory):
    class Meta:
        model = Article
        django_get_or_create = ("code_article",)

    code_article = factory.Sequence(lambda n: f"ART{n:04d}")
    designation = factory.Sequence(lambda n: f"Article {n}")
    categorie = factory.SubFactory(CategorieArticleFactory)
    unite_mesure = "U"
    prix_unitaire_moyen = "1000.00"
    actif = True


class ParametreStockFactory(DjangoModelFactory):
    class Meta:
        model = ParametreStock

    article = factory.SubFactory(ArticleFactory)
    magasin = factory.SubFactory(MagasinFactory)
    seuil_min = "10.00"
    seuil_max = "100.00"
    delai_approvisionnement_jours = 15
    actif = True


class ImportBatchFactory(DjangoModelFactory):
    class Meta:
        model = ImportBatch

    type_import = TypeImport.MOUVEMENTS_STOCK
    fichier = factory.django.FileField(filename="mouvements.csv")
    nom_fichier_original = "mouvements.csv"
    utilisateur = factory.SubFactory(UtilisateurFactory)
    statut = StatutImport.REUSSI
    nb_lignes_total = 0
    nb_lignes_importees = 0
    nb_lignes_rejetees = 0


class MouvementStockFactory(DjangoModelFactory):
    class Meta:
        model = MouvementStock

    import_batch = factory.SubFactory(ImportBatchFactory)
    article = factory.SubFactory(ArticleFactory)
    magasin = factory.SubFactory(MagasinFactory)
    type_mouvement = TypeMouvement.ENTREE
    quantite = "10.00"
    valeur_unitaire = "1000.00"
    date_mouvement = factory.LazyFunction(timezone.localdate)


class StockTheoriqueFactory(DjangoModelFactory):
    class Meta:
        model = StockTheorique

    article = factory.SubFactory(ArticleFactory)
    magasin = factory.SubFactory(MagasinFactory)
    quantite_theorique = "100.00"
    valeur_theorique = "100000.00"
    consommation_moyenne_journaliere = "1.0000"
    couverture_jours = "100.00"


class ScoreApprovisionnementFactory(DjangoModelFactory):
    class Meta:
        model = ScoreApprovisionnement

    article = factory.SubFactory(ArticleFactory)
    magasin = factory.SubFactory(MagasinFactory)
    score_rupture = "0.00"
    niveau_rupture = NiveauRisque.FAIBLE
    score_dormance = "0.00"
    niveau_dormance = NiveauRisque.FAIBLE
    score_priorite = "0.00"
    niveau_priorite = NiveauRisque.FAIBLE


class KPISnapshotFactory(DjangoModelFactory):
    class Meta:
        model = KPISnapshot

    magasin = factory.SubFactory(MagasinFactory)


class PrevisionConsommationFactory(DjangoModelFactory):
    class Meta:
        model = PrevisionConsommation

    article = factory.SubFactory(ArticleFactory)
    magasin = factory.SubFactory(MagasinFactory)
    methode = MethodePrevision.MOYENNE_MOBILE
    horizon_jours = 30


class AlerteFactory(DjangoModelFactory):
    class Meta:
        model = Alerte

    type_alerte = TypeAlerte.RUPTURE
    niveau = NiveauRisque.ELEVE
    titre = "Alerte test"
    message = "Message test"
