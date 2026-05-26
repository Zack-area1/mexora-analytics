"""
Phase EXTRACT — Lecture des 4 fichiers sources bruts.
Chaque fonction retourne un DataFrame pandas non modifié.
"""

import json
import logging
import pandas as pd

from config.settings import (
    SOURCE_COMMANDES,
    SOURCE_PRODUITS,
    SOURCE_CLIENTS,
    SOURCE_REGIONS,
)


def extract_commandes(filepath: str = SOURCE_COMMANDES) -> pd.DataFrame:
    """
    Extrait les commandes depuis le fichier CSV source.
    Charge tout en str pour éviter les conversions implicites.

    Args:
        filepath: Chemin vers commandes_mexora.csv.

    Returns:
        DataFrame brut (colonnes en str).
    """
    logger = logging.getLogger("mexora_etl")
    logger.info(f"[EXTRACT] Lecture du fichier : {filepath}")
    df = pd.read_csv(filepath, encoding="utf-8", dtype=str)
    logger.info(f"[EXTRACT] Commandes : {len(df)} lignes extraites")
    return df


def extract_produits(filepath: str = SOURCE_PRODUITS) -> pd.DataFrame:
    """
    Extrait les produits depuis le fichier JSON.

    Args:
        filepath: Chemin vers produits_mexora.json.

    Returns:
        DataFrame brut des produits.
    """
    logger = logging.getLogger("mexora_etl")
    logger.info(f"[EXTRACT] Lecture du fichier : {filepath}")
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    df = pd.DataFrame(data["produits"])
    logger.info(f"[EXTRACT] Produits : {len(df)} lignes extraites")
    return df


def extract_clients(filepath: str = SOURCE_CLIENTS) -> pd.DataFrame:
    """
    Extrait les clients depuis le fichier CSV source.
    Charge tout en str pour éviter les conversions implicites.

    Args:
        filepath: Chemin vers clients_mexora.csv.

    Returns:
        DataFrame brut (colonnes en str).
    """
    logger = logging.getLogger("mexora_etl")
    logger.info(f"[EXTRACT] Lecture du fichier : {filepath}")
    df = pd.read_csv(filepath, encoding="utf-8", dtype=str)
    logger.info(f"[EXTRACT] Clients : {len(df)} lignes extraites")
    return df


def extract_regions(filepath: str = SOURCE_REGIONS) -> pd.DataFrame:
    """
    Extrait le référentiel géographique des régions du Maroc.

    Args:
        filepath: Chemin vers regions_maroc.csv.

    Returns:
        DataFrame propre du référentiel.
    """
    logger = logging.getLogger("mexora_etl")
    logger.info(f"[EXTRACT] Lecture du fichier : {filepath}")
    df = pd.read_csv(filepath, encoding="utf-8", dtype=str)
    logger.info(f"[EXTRACT] Régions : {len(df)} lignes extraites")
    return df
