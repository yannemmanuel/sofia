"""Lecture et validation des fichiers Excel/CSV exportés du système JADE.

Ce module ne touche pas à la base de données pour la partie "parsing pur" (lecture fichier,
résolution des colonnes, parsing des valeurs), ce qui le rend testable unitairement sans Django.
La résolution des références (article/magasin/fournisseur) est, elle, injectée via un `cache`
(voir `services.ReferentielCache`) pour rester découplée du modèle d'accès aux données.
"""
import unicodedata
from datetime import datetime
from decimal import Decimal, InvalidOperation

import pandas as pd

from .models import TypeMouvement

# Mapping canonique -> synonymes d'en-têtes couramment rencontrés dans les exports JADE.
# Étend librement cette liste au fur et à mesure des formats réels observés sur le terrain.
MAPPING_PAR_DEFAUT = {
    "code_article": ["code_article", "code article", "article", "code produit", "codearticle"],
    "code_magasin": ["code_magasin", "magasin", "code magasin", "depot", "dépôt", "code depot"],
    "type_mouvement": ["type_mouvement", "type mouvement", "type", "sens", "nature mouvement", "nature"],
    "quantite": ["quantite", "quantité", "qte", "qte_mvt", "quantite mouvement", "qte mvt"],
    "valeur_unitaire": ["valeur_unitaire", "prix_unitaire", "pu", "prix unitaire", "cmu", "cump"],
    "date_mouvement": ["date_mouvement", "date mouvement", "date", "date_mvt", "date piece", "date mvt"],
    "reference_piece": ["reference_piece", "reference", "num_piece", "n piece", "piece", "n bon"],
    "code_fournisseur": ["code_fournisseur", "fournisseur", "code fournisseur", "tiers", "code tiers"],
    "libelle_fournisseur": ["fournisseur_libelle", "raison sociale", "nom fournisseur", "libelle fournisseur"],
}

SYNONYMES_TYPE_MOUVEMENT = {
    "ENTREE": TypeMouvement.ENTREE, "E": TypeMouvement.ENTREE, "IN": TypeMouvement.ENTREE,
    "ENTREE STOCK": TypeMouvement.ENTREE, "APPRO": TypeMouvement.ENTREE,
    "SORTIE": TypeMouvement.SORTIE, "S": TypeMouvement.SORTIE, "OUT": TypeMouvement.SORTIE,
    "SORTIE STOCK": TypeMouvement.SORTIE, "CONSOMMATION": TypeMouvement.SORTIE,
    "TRANSFERT ENTRANT": TypeMouvement.TRANSFERT_ENTRANT, "TE": TypeMouvement.TRANSFERT_ENTRANT,
    "TRANSFERT SORTANT": TypeMouvement.TRANSFERT_SORTANT, "TS": TypeMouvement.TRANSFERT_SORTANT,
    "AJUSTEMENT POSITIF": TypeMouvement.AJUSTEMENT_POSITIF, "AJUSTEMENT +": TypeMouvement.AJUSTEMENT_POSITIF,
    "INVENTAIRE +": TypeMouvement.AJUSTEMENT_POSITIF,
    "AJUSTEMENT NEGATIF": TypeMouvement.AJUSTEMENT_NEGATIF, "AJUSTEMENT -": TypeMouvement.AJUSTEMENT_NEGATIF,
    "INVENTAIRE -": TypeMouvement.AJUSTEMENT_NEGATIF,
}

FORMATS_DATE = ["%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d.%m.%Y"]

CHAMPS_OBLIGATOIRES = ["code_article", "code_magasin", "type_mouvement", "quantite", "date_mouvement"]

EXTENSIONS_AUTORISEES = ("xlsx", "xls", "csv")


class LigneInvalideError(Exception):
    """Levée quand une ligne source ne peut pas être transformée en mouvement de stock valide."""

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class FichierImportError(Exception):
    """Levée quand le fichier lui-même est illisible (format, encodage, structure)."""


def normaliser_texte(texte) -> str:
    """Normalise un libellé : minuscule, sans accents, espaces compressés (pour matcher les synonymes)."""
    texte = str(texte).strip().lower()
    texte = "".join(c for c in unicodedata.normalize("NFKD", texte) if not unicodedata.combining(c))
    return " ".join(texte.split())


def lire_fichier(fichier, nom_fichier: str, configuration=None) -> pd.DataFrame:
    """Charge un fichier Excel/CSV en DataFrame avec toutes les valeurs en texte brut.

    Tout est lu en `str` afin de garder le contrôle total sur le parsing des nombres/dates dans
    `parsers.py` plutôt que de subir les conversions implicites (parfois erronées) de pandas.
    """
    extension = nom_fichier.lower().rsplit(".", 1)[-1] if "." in nom_fichier else ""
    if extension not in EXTENSIONS_AUTORISEES:
        raise FichierImportError(f"Extension non supportée : .{extension}. Attendu : {EXTENSIONS_AUTORISEES}")

    try:
        if extension in ("xlsx", "xls"):
            df = pd.read_excel(fichier, dtype=str)
        else:
            separateur = getattr(configuration, "separateur_csv", None) or ";"
            encodage = getattr(configuration, "encodage", None) or "utf-8"
            try:
                df = pd.read_csv(fichier, sep=separateur, dtype=str, encoding=encodage, keep_default_na=False)
            except UnicodeDecodeError:
                fichier.seek(0)
                df = pd.read_csv(fichier, sep=separateur, dtype=str, encoding="latin-1", keep_default_na=False)
    except FichierImportError:
        raise
    except Exception as exc:  # pandas peut lever des erreurs très diverses selon le fichier
        raise FichierImportError(f"Fichier illisible ou corrompu : {exc}") from exc

    if df.empty:
        raise FichierImportError("Le fichier ne contient aucune ligne de données.")

    df.columns = [normaliser_texte(c) for c in df.columns]
    return df.fillna("")


def construire_mapping_colonnes(colonnes_fichier, mapping_personnalise: dict | None = None) -> dict:
    """Résout, pour chaque champ canonique, le nom de colonne réel présent dans le fichier."""
    mapping_source = {champ: list(synonymes) for champ, synonymes in MAPPING_PAR_DEFAUT.items()}
    if mapping_personnalise:
        for champ, synonymes in mapping_personnalise.items():
            mapping_source[champ] = synonymes

    colonnes_disponibles = set(colonnes_fichier)
    resultat = {}
    for champ, synonymes in mapping_source.items():
        for synonyme in synonymes:
            cle = normaliser_texte(synonyme)
            if cle in colonnes_disponibles:
                resultat[champ] = cle
                break
    return resultat


def _parser_quantite(valeur: str) -> Decimal:
    valeur_nettoyee = valeur.strip().replace(" ", "").replace(",", ".")
    try:
        quantite = Decimal(valeur_nettoyee)
    except InvalidOperation as exc:
        raise LigneInvalideError(f"Quantité invalide : '{valeur}'") from exc
    if quantite <= 0:
        raise LigneInvalideError(f"Quantité doit être strictement positive : '{valeur}'")
    return quantite


def _parser_valeur_unitaire(valeur: str) -> Decimal | None:
    if not valeur or not valeur.strip():
        return None
    valeur_nettoyee = valeur.strip().replace(" ", "").replace(",", ".")
    try:
        return Decimal(valeur_nettoyee)
    except InvalidOperation as exc:
        raise LigneInvalideError(f"Valeur unitaire invalide : '{valeur}'") from exc


def _parser_date(valeur: str):
    valeur = valeur.strip()
    if not valeur:
        return None
    for fmt in FORMATS_DATE:
        try:
            return datetime.strptime(valeur[:19].split(" ")[0], fmt).date()
        except ValueError:
            continue
    try:
        horodatage = pd.to_datetime(valeur, dayfirst=True, errors="raise")
        return horodatage.date()
    except (ValueError, TypeError):
        return None


def _resoudre_type_mouvement(valeur: str):
    cle = valeur.strip().upper()
    if cle in SYNONYMES_TYPE_MOUVEMENT:
        return SYNONYMES_TYPE_MOUVEMENT[cle]
    cle_normalisee = normaliser_texte(valeur).upper()
    return SYNONYMES_TYPE_MOUVEMENT.get(cle_normalisee)


def valider_et_transformer_ligne(ligne: dict, mapping: dict, cache) -> dict:
    """Transforme une ligne brute (dict colonne -> valeur) en données prêtes pour `MouvementStock`.

    `cache` doit exposer `get_article(code)`, `get_magasin(code)` et
    `get_or_create_fournisseur(code, libelle)` (voir `services.ReferentielCache`).
    Lève `LigneInvalideError` avec un message explicite si la ligne doit être rejetée.
    """
    valeurs = {champ: str(ligne.get(colonne, "")).strip() for champ, colonne in mapping.items()}

    manquants = [c for c in CHAMPS_OBLIGATOIRES if not valeurs.get(c)]
    if manquants:
        raise LigneInvalideError(f"Champ(s) obligatoire(s) manquant(s) : {', '.join(manquants)}")

    article = cache.get_article(valeurs["code_article"])
    if article is None:
        raise LigneInvalideError(f"Article absent du référentiel : '{valeurs['code_article']}'")

    magasin = cache.get_magasin(valeurs["code_magasin"])
    if magasin is None:
        raise LigneInvalideError(f"Magasin absent du référentiel : '{valeurs['code_magasin']}'")

    type_mouvement = _resoudre_type_mouvement(valeurs["type_mouvement"])
    if type_mouvement is None:
        raise LigneInvalideError(f"Type de mouvement non reconnu : '{valeurs['type_mouvement']}'")

    quantite = _parser_quantite(valeurs["quantite"])
    valeur_unitaire = _parser_valeur_unitaire(valeurs.get("valeur_unitaire", ""))

    date_mouvement = _parser_date(valeurs["date_mouvement"])
    if date_mouvement is None:
        raise LigneInvalideError(f"Date de mouvement invalide : '{valeurs['date_mouvement']}'")

    fournisseur = None
    code_fournisseur = valeurs.get("code_fournisseur")
    if code_fournisseur:
        fournisseur = cache.get_or_create_fournisseur(code_fournisseur, valeurs.get("libelle_fournisseur"))

    return {
        "article": article,
        "magasin": magasin,
        "fournisseur": fournisseur,
        "type_mouvement": type_mouvement,
        "quantite": quantite,
        "valeur_unitaire": valeur_unitaire,
        "date_mouvement": date_mouvement,
        "reference_piece": valeurs.get("reference_piece", ""),
        "donnees_brutes": ligne,
    }
