"""
Phase TRANSFORM — Nettoyage des produits Mexora.

Règles appliquées :
  R1 - Normalisation de la casse des catégories (title case)
  R2 - Gestion des prix_catalogue null (imputation par médiane de la catégorie)
  R3 - Conservation du champ 'actif' pour la logique SCD Type 2
"""

import logging

import pandas as pd


def transform_produits(df: pd.DataFrame) -> pd.DataFrame:
    """
    Nettoie le DataFrame des produits.

    Args:
        df: DataFrame brut des produits.

    Returns:
        DataFrame produits nettoyé.
    """
    logger = logging.getLogger("mexora_etl")
    initial = len(df)
    logger.info(f"[TRANSFORM:produits] Début — {initial} lignes")

    # ================================================================
    # R1 — Normalisation de la casse des catégories et sous-catégories
    #       Règle métier : "ELECTRONIQUE", "electronique", "Electronique"
    #       → "Electronique" (title case)
    # ================================================================
    if "categorie" in df.columns:
        before = df["categorie"].unique().tolist()
        df["categorie"] = df["categorie"].str.strip().str.title()
        after = df["categorie"].unique().tolist()
        logger.info(
            f"[TRANSFORM:produits] R1 — Catégories normalisées : "
            f"{len(before)} valeurs uniques → {len(after)} après normalisation"
        )
        if len(before) != len(after):
            logger.info(
                f"[TRANSFORM:produits] R1 — Avant: {before} / Après: {after}"
            )

    if "sous_categorie" in df.columns:
        df["sous_categorie"] = df["sous_categorie"].str.strip().str.title()

    if "marque" in df.columns:
        df["marque"] = df["marque"].str.strip().str.title()

    if "origine_pays" in df.columns:
        df["origine_pays"] = df["origine_pays"].str.strip().str.title()

    # ================================================================
    # R2 — Prix catalogue null
    #       Règle métier : imputer par la médiane de la catégorie.
    #       Si toute la catégorie est nulle → 0
    # ================================================================
    if "prix_catalogue" in df.columns:
        df["prix_catalogue"] = pd.to_numeric(df["prix_catalogue"], errors="coerce")
        nb_null = df["prix_catalogue"].isna().sum()
        if nb_null > 0:
            # Imputation par médiane de la catégorie
            df["prix_catalogue"] = df.groupby("categorie")[
                "prix_catalogue"
            ].transform(lambda x: x.fillna(x.median()))
            # Si encore des null (catégorie entièrement nulle) → 0
            still_null = df["prix_catalogue"].isna().sum()
            df["prix_catalogue"] = df["prix_catalogue"].fillna(0)
            logger.info(
                f"[TRANSFORM:produits] R2 — Prix catalogue : "
                f"{nb_null} valeurs nulles → imputées par médiane catégorie, "
                f"{still_null} résiduelles → 0"
            )
        else:
            logger.info(
                f"[TRANSFORM:produits] R2 — Prix catalogue : aucun null"
            )

    # ================================================================
    # R3 — Conservation du flag 'actif'
    #       Règle métier : les produits inactifs existent dans les ventes,
    #       ils doivent donc être présents dans la dimension (SCD Type 2).
    #       On conserve le flag tel quel.
    # ================================================================
    if "actif" in df.columns:
        nb_inactifs = (~df["actif"].astype(bool)).sum()
        logger.info(
            f"[TRANSFORM:produits] R3 — Flag actif : "
            f"{len(df) - nb_inactifs} actifs, {nb_inactifs} inactifs (conservés)"
        )

    # ================================================================
    # Bilan
    # ================================================================
    final = len(df)
    logger.info(
        f"[TRANSFORM:produits] BILAN : {initial} → {final} lignes "
        f"({initial - final} supprimées)"
    )
    return df
