"""
Phase TRANSFORM — Nettoyage des commandes Mexora.

7 règles de nettoyage documentées :
  R1 - Suppression des doublons sur id_commande (garder dernière occurrence)
  R2 - Standardisation des dates (format cible : YYYY-MM-DD)
  R3 - Harmonisation des noms de villes via le référentiel regions_maroc
  R4 - Standardisation des statuts de commande
  R5 - Suppression des lignes avec quantite <= 0
  R6 - Suppression des lignes avec prix_unitaire = 0 (commandes test)
  R7 - Remplacement des id_livreur manquants par la valeur '-1'
"""

import logging
import pandas as pd

from config.settings import LIVREUR_INCONNU_ID


def _build_ville_mapping(df_regions: pd.DataFrame) -> dict:
    """
    Construit un dictionnaire de mapping des variantes de noms de ville
    vers le nom standardisé (nom_ville_standard).
    Gère les variantes : minuscule, majuscule, codes (CASA, TNG, MRK...)
    """
    mapping = {}
    for _, row in df_regions.iterrows():
        std = row["nom_ville_standard"].strip()
        code = row["code_ville"].strip()

        # Nom standard en minuscule
        mapping[std.lower()] = std
        # Code ville
        mapping[code.lower()] = std
        # Variantes connues (ajouter selon exploration des données)
        mapping[code.upper()] = std

    # Ajout manuel des variantes observées dans les données
    extras = {
        "casa": "Casablanca",
        "tng": "Tanger",
        "tnja": "Tanger",
        "tanger": "Tanger",
        "rabat": "Rabat",
        "rbt": "Rabat",
        "fes": "Fès",
        "fès": "Fès",
        "mrk": "Marrakech",
        "marrakech": "Marrakech",
        "agadir": "Agadir",
        "agd": "Agadir",
        "oujda": "Oujda",
        "ouj": "Oujda",
        "meknes": "Meknès",
        "mkn": "Meknès",
        "meknès": "Meknès",
        "laâyoune": "Laâyoune",
        "laayoune": "Laâyoune",
        "laa": "Laâyoune",
        "khouribga": "Khouribga",
        "kch": "Khouribga",
    }
    mapping.update({k.lower(): v for k, v in extras.items()})

    return mapping


def transform_commandes(df: pd.DataFrame, df_regions: pd.DataFrame) -> pd.DataFrame:
    """
    Applique l'ensemble des règles de nettoyage sur les commandes Mexora.

    Args:
        df:         DataFrame brut des commandes.
        df_regions: DataFrame du référentiel géographique.

    Returns:
        DataFrame nettoyé.
    """
    logger = logging.getLogger("mexora_etl")
    initial = len(df)
    logger.info(f"[TRANSFORM:commandes] Début — {initial} lignes")

    # ================================================================
    # R1 — Suppression des doublons sur id_commande
    #       Règle métier : conserver la dernière occurrence (keep='last')
    # ================================================================
    df = df.drop_duplicates(subset=["id_commande"], keep="last")
    r1_removed = initial - len(df)
    logger.info(
        f"[TRANSFORM:commandes] R1 — Doublons id_commande : "
        f"{r1_removed} lignes supprimées "
        f"({r1_removed / initial * 100:.1f}% du total)"
    )

    # ================================================================
    # R2 — Standardisation des dates (YYYY-MM-DD)
    #       Règle métier : accepter les formats mixtes, supprimer les
    #       dates invalides.
    # ================================================================
    before_r2 = len(df)
    df["date_commande"] = pd.to_datetime(
        df["date_commande"], format="mixed", dayfirst=True, errors="coerce"
    )
    # Tenter aussi date_livraison
    df["date_livraison"] = pd.to_datetime(
        df["date_livraison"], format="mixed", dayfirst=True, errors="coerce"
    )
    dates_invalides = df["date_commande"].isna().sum()
    df = df.dropna(subset=["date_commande"])
    logger.info(
        f"[TRANSFORM:commandes] R2 — Dates : {dates_invalides} dates invalides "
        f"supprimées ({dates_invalides / before_r2 * 100:.1f}%)"
    )

    # ================================================================
    # R3 — Harmonisation des villes via le référentiel
    #       Règle métier : normaliser en minuscule, mapper vers le nom
    #       standard du référentiel. Les villes non reconnues → 'Non renseignée'
    # ================================================================
    mapping_villes = _build_ville_mapping(df_regions)
    before_r3 = len(df)
    villes_originales = df["ville_livraison"].copy()
    df["ville_livraison"] = (
        df["ville_livraison"]
        .str.strip()
        .str.lower()
        .map(mapping_villes)
        .fillna("Non renseignée")
    )
    nb_modifiees = (villes_originales != df["ville_livraison"]).sum()
    nb_non_renseignees = (df["ville_livraison"] == "Non renseignée").sum()
    logger.info(
        f"[TRANSFORM:commandes] R3 — Villes : {nb_modifiees} villes harmonisées, "
        f"{nb_non_renseignees} non reconnues → 'Non renseignée'"
    )

    # ================================================================
    # R4 — Standardisation des statuts
    #       Règle métier : mapper les variantes vers un vocabulaire
    #       contrôlé : livré, annulé, en_cours, retourné.
    #       La casse est ignorée (str.lower() avant mapping).
    # ================================================================
    mapping_statuts = {
        # livré
        "livré": "livré", "livre": "livré", "livree": "livré",
        "done": "livré",
        # annulé
        "annulé": "annulé", "annule": "annulé", "annulee": "annulé",
        "ko": "annulé",
        # en_cours
        "en_cours": "en_cours", "en cours": "en_cours",
        "ok": "en_cours",
        # retourné
        "retourné": "retourné", "retourne": "retourné",
        "retour": "retourné",
    }
    before_r4 = df["statut"].copy()
    df["statut"] = df["statut"].str.strip().str.lower().replace(mapping_statuts)
    nb_r4_mod = (before_r4 != df["statut"]).sum()

    # Détecter les statuts qui n'ont pas été mappés
    statuts_valides = {"livré", "annulé", "en_cours", "retourné"}
    masque_invalide = ~df["statut"].isin(statuts_valides)
    nb_invalides = masque_invalide.sum()
    if nb_invalides > 0:
        valeurs_inconnues = df.loc[masque_invalide, "statut"].unique()
        logger.warning(
            f"[TRANSFORM:commandes] R4 — {nb_invalides} statuts non reconnus "
            f"({valeurs_inconnues}) → classés 'inconnu'"
        )
        df.loc[masque_invalide, "statut"] = "inconnu"

    logger.info(
        f"[TRANSFORM:commandes] R4 — Statuts : {nb_r4_mod} valeurs standardisées, "
        f"{nb_invalides} non reconnues"
    )

    # ================================================================
    # R5 — Suppression des quantités <= 0
    #       Règle métier : erreurs de saisie, supprimer la ligne
    # ================================================================
    before_r5 = len(df)
    df = df[df["quantite"].astype(float) > 0]
    r5_removed = before_r5 - len(df)
    logger.info(
        f"[TRANSFORM:commandes] R5 — Quantités <= 0 : "
        f"{r5_removed} lignes supprimées"
    )

    # ================================================================
    # R6 — Suppression des prix unitaires à 0 (commandes test)
    #       Règle métier : commandes test, à exclure des analyses
    # ================================================================
    before_r6 = len(df)
    df = df[df["prix_unitaire"].astype(float) > 0]
    r6_removed = before_r6 - len(df)
    logger.info(
        f"[TRANSFORM:commandes] R6 — Prix unitaire = 0 : "
        f"{r6_removed} commandes test supprimées"
    )

    # ================================================================
    # R7 — Remplacement des id_livreur manquants
    #       Règle métier : livreur inconnu → valeur sentinelle '-1'
    # ================================================================
    nb_manquants = df["id_livreur"].isna().sum()
    df["id_livreur"] = df["id_livreur"].fillna(LIVREUR_INCONNU_ID)
    logger.info(
        f"[TRANSFORM:commandes] R7 — Livreurs : {nb_manquants} valeurs "
        f"manquantes remplacées par '{LIVREUR_INCONNU_ID}'"
    )

    # ================================================================
    # Bilan
    # ================================================================
    final = len(df)
    logger.info(
        f"[TRANSFORM:commandes] BILAN : {initial} → {final} lignes "
        f"({initial - final} supprimées, {initial - final} au total)"
    )
    return df
