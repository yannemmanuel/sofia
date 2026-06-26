"""Tests unitaires purs (sans base de données) du module `parsers.py`.

`cache` est simulé par un stub plutôt que `services.ReferentielCache` afin que ces tests
n'aient besoin d'aucune fixture Django, conformément à l'intention du module (cf. son docstring).
"""
from datetime import date
from decimal import Decimal
from io import BytesIO

import pytest

from apps.data_imports import parsers
from apps.data_imports.models import TypeMouvement


class CacheSimule:
    def __init__(self, articles=None, magasins=None):
        self.articles = articles or {}
        self.magasins = magasins or {}
        self.fournisseurs_crees = []

    def get_article(self, code):
        return self.articles.get(code.strip().upper())

    def get_magasin(self, code):
        return self.magasins.get(code.strip().upper())

    def get_or_create_fournisseur(self, code, libelle):
        fournisseur = ("FOURNISSEUR", code.strip().upper(), libelle)
        self.fournisseurs_crees.append(fournisseur)
        return fournisseur


class TestNormaliserTexte:
    def test_supprime_accents_et_mets_en_minuscule(self):
        assert parsers.normaliser_texte("Code Article") == "code article"
        assert parsers.normaliser_texte("Dépôt") == "depot"

    def test_compresse_les_espaces(self):
        assert parsers.normaliser_texte("  code   article  ") == "code article"


class TestConstruireMappingColonnes:
    def test_resout_les_synonymes_par_defaut(self):
        colonnes = ["code article", "magasin", "qte", "date", "type"]
        mapping = parsers.construire_mapping_colonnes(colonnes)
        assert mapping["code_article"] == "code article"
        assert mapping["code_magasin"] == "magasin"
        assert mapping["quantite"] == "qte"
        assert mapping["date_mouvement"] == "date"
        assert mapping["type_mouvement"] == "type"

    def test_colonne_absente_non_mappee(self):
        mapping = parsers.construire_mapping_colonnes(["code article"])
        assert "code_fournisseur" not in mapping

    def test_mapping_personnalise_prioritaire(self):
        mapping = parsers.construire_mapping_colonnes(
            ["ref_jade"], mapping_personnalise={"code_article": ["ref_jade"]}
        )
        assert mapping["code_article"] == "ref_jade"


class TestParserQuantite:
    def test_entier_simple(self):
        assert parsers._parser_quantite("10") == Decimal("10")

    def test_virgule_decimale(self):
        assert parsers._parser_quantite("10,5") == Decimal("10.5")

    def test_espaces_milliers(self):
        assert parsers._parser_quantite("1 000") == Decimal("1000")

    def test_invalide_leve_erreur(self):
        with pytest.raises(parsers.LigneInvalideError):
            parsers._parser_quantite("XX")

    def test_zero_leve_erreur(self):
        with pytest.raises(parsers.LigneInvalideError):
            parsers._parser_quantite("0")

    def test_negatif_leve_erreur(self):
        with pytest.raises(parsers.LigneInvalideError):
            parsers._parser_quantite("-5")


class TestParserValeurUnitaire:
    def test_vide_retourne_none(self):
        assert parsers._parser_valeur_unitaire("") is None
        assert parsers._parser_valeur_unitaire("   ") is None

    def test_valeur_valide(self):
        assert parsers._parser_valeur_unitaire("1500,75") == Decimal("1500.75")

    def test_invalide_leve_erreur(self):
        with pytest.raises(parsers.LigneInvalideError):
            parsers._parser_valeur_unitaire("abc")


class TestParserDate:
    @pytest.mark.parametrize(
        "valeur,attendu",
        [
            ("2026-01-15", date(2026, 1, 15)),
            ("15/01/2026", date(2026, 1, 15)),
            ("15-01-2026", date(2026, 1, 15)),
            ("2026/01/15", date(2026, 1, 15)),
            ("15.01.2026", date(2026, 1, 15)),
        ],
    )
    def test_formats_supportes(self, valeur, attendu):
        assert parsers._parser_date(valeur) == attendu

    def test_vide_retourne_none(self):
        assert parsers._parser_date("") is None

    def test_invalide_retourne_none(self):
        assert parsers._parser_date("pas une date") is None


class TestResoudreTypeMouvement:
    @pytest.mark.parametrize(
        "valeur,attendu",
        [
            ("ENTREE", TypeMouvement.ENTREE),
            ("E", TypeMouvement.ENTREE),
            ("entree stock", TypeMouvement.ENTREE),
            ("SORTIE", TypeMouvement.SORTIE),
            ("Consommation", TypeMouvement.SORTIE),
            ("TE", TypeMouvement.TRANSFERT_ENTRANT),
            ("ajustement +", TypeMouvement.AJUSTEMENT_POSITIF),
            ("Inventaire -", TypeMouvement.AJUSTEMENT_NEGATIF),
        ],
    )
    def test_synonymes_connus(self, valeur, attendu):
        assert parsers._resoudre_type_mouvement(valeur) == attendu

    def test_valeur_inconnue_retourne_none(self):
        assert parsers._resoudre_type_mouvement("INCONNU") is None


class TestValiderEtTransformerLigne:
    def _mapping(self):
        return {
            "code_article": "code_article",
            "code_magasin": "code_magasin",
            "type_mouvement": "type_mouvement",
            "quantite": "quantite",
            "date_mouvement": "date_mouvement",
            "valeur_unitaire": "valeur_unitaire",
            "code_fournisseur": "code_fournisseur",
            "libelle_fournisseur": "libelle_fournisseur",
        }

    def _ligne_valide(self):
        return {
            "code_article": "ART0001",
            "code_magasin": "MAG001",
            "type_mouvement": "ENTREE",
            "quantite": "10",
            "date_mouvement": "2026-01-15",
            "valeur_unitaire": "1000",
            "code_fournisseur": "",
            "libelle_fournisseur": "",
        }

    def _cache(self):
        return CacheSimule(articles={"ART0001": "ARTICLE_X"}, magasins={"MAG001": "MAGASIN_Y"})

    def test_ligne_valide_complete(self):
        donnees = parsers.valider_et_transformer_ligne(self._ligne_valide(), self._mapping(), self._cache())
        assert donnees["article"] == "ARTICLE_X"
        assert donnees["magasin"] == "MAGASIN_Y"
        assert donnees["type_mouvement"] == TypeMouvement.ENTREE
        assert donnees["quantite"] == Decimal("10")
        assert donnees["valeur_unitaire"] == Decimal("1000")
        assert donnees["date_mouvement"] == date(2026, 1, 15)
        assert donnees["fournisseur"] is None

    def test_champ_obligatoire_manquant(self):
        ligne = self._ligne_valide()
        ligne["code_article"] = ""
        with pytest.raises(parsers.LigneInvalideError, match="manquant"):
            parsers.valider_et_transformer_ligne(ligne, self._mapping(), self._cache())

    def test_article_absent_du_referentiel(self):
        ligne = self._ligne_valide()
        ligne["code_article"] = "INCONNU"
        with pytest.raises(parsers.LigneInvalideError, match="Article absent"):
            parsers.valider_et_transformer_ligne(ligne, self._mapping(), self._cache())

    def test_magasin_absent_du_referentiel(self):
        ligne = self._ligne_valide()
        ligne["code_magasin"] = "INCONNU"
        with pytest.raises(parsers.LigneInvalideError, match="Magasin absent"):
            parsers.valider_et_transformer_ligne(ligne, self._mapping(), self._cache())

    def test_type_mouvement_non_reconnu(self):
        ligne = self._ligne_valide()
        ligne["type_mouvement"] = "BIDON"
        with pytest.raises(parsers.LigneInvalideError, match="Type de mouvement"):
            parsers.valider_et_transformer_ligne(ligne, self._mapping(), self._cache())

    def test_quantite_invalide(self):
        ligne = self._ligne_valide()
        ligne["quantite"] = "XX"
        with pytest.raises(parsers.LigneInvalideError, match="Quantité"):
            parsers.valider_et_transformer_ligne(ligne, self._mapping(), self._cache())

    def test_date_invalide(self):
        ligne = self._ligne_valide()
        ligne["date_mouvement"] = "pas une date"
        with pytest.raises(parsers.LigneInvalideError, match="Date de mouvement"):
            parsers.valider_et_transformer_ligne(ligne, self._mapping(), self._cache())

    def test_fournisseur_resolu_si_code_present(self):
        ligne = self._ligne_valide()
        ligne["code_fournisseur"] = "FOUR01"
        ligne["libelle_fournisseur"] = "Acme"
        cache = self._cache()
        donnees = parsers.valider_et_transformer_ligne(ligne, self._mapping(), cache)
        assert donnees["fournisseur"] == ("FOURNISSEUR", "FOUR01", "Acme")
        assert len(cache.fournisseurs_crees) == 1


class TestLireFichier:
    def test_extension_non_supportee(self):
        with pytest.raises(parsers.FichierImportError, match="Extension non supportée"):
            parsers.lire_fichier(BytesIO(b"contenu"), "fichier.txt")

    def test_csv_valide(self):
        contenu = "code_article;code_magasin;quantite\nART0001;MAG001;10\n".encode("utf-8")
        dataframe = parsers.lire_fichier(BytesIO(contenu), "mouvements.csv")
        assert list(dataframe.columns) == ["code_article", "code_magasin", "quantite"]
        assert len(dataframe) == 1

    def test_csv_vide_leve_erreur(self):
        contenu = "code_article;code_magasin;quantite\n".encode("utf-8")
        with pytest.raises(parsers.FichierImportError, match="aucune ligne"):
            parsers.lire_fichier(BytesIO(contenu), "vide.csv")

    def test_normalise_les_entetes(self):
        contenu = "Code Article;Magasin;Qté\nART0001;MAG001;10\n".encode("utf-8")
        dataframe = parsers.lire_fichier(BytesIO(contenu), "mouvements.csv")
        assert "code article" in dataframe.columns
