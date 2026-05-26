"""
Phase TRANSFORM — Nettoyage des clients Mexora.

5 règles de nettoyage documentées :
  R1 - Déduplication sur email normalisé (garder inscription la + récente)
  R2 - Standardisation du sexe (cible : 'm' / 'f' / 'inconnu')
  R3 - Validation des dates de naissance (âge entre 16 et 100 ans)
  R4 - Validation du format email (regex RFC-like)
  R5 - Harmonisation des villes via référentiel régions
"""

import logging
import re
from datetime import date

import pandas as pd

from config.settings import AGE_MIN, AGE_MAX


def _build_ville_mapping(df_regions: pd.DataFrame) -> dict:
    """Identique à celui de clean_commandes — centralisé ici pour l'indépendance."""
    mapping = {}
    for _, row in df_regions.iterrows():
        std = row["nom_ville_standard"].strip()
        code = row["code_ville"].strip()
        mapping[std.lower()] = std
        mapping[code.lower()] = std
    extras = {
        "casa": "Casablanca", "tng": "Tanger", "tnja": "Tanger",
        "tanger": "Tanger", "rabat": "Rabat", "rbt": "Rabat",
        "fes": "Fès", "fès": "Fès", "mrk": "Marrakech",
        "marrakech": "Marrakech", "agadir": "Agadir", "agd": "Agadir",
        "oujda": "Oujda", "ouj": "Oujda", "meknes": "Meknès",
        "mkn": "Meknès", "meknès": "Meknès",
        "laâyoune": "Laâyoune", "laayoune": "Laâyoune", "laa": "Laâyoune",
        "khouribga": "Khouribga", "kch": "Khouribga",
    }
    mapping.update({k.lower(): v for k, v in extras.items()})
    return mapping


# Pattern email simplifié mais robuste
EMAIL_PATTERN = re.compile(
    r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
)


def transform_clients(df: pd.DataFrame, df_regions: pd.DataFrame) -> pd.DataFrame:
    """
    Applique les règles de nettoyage sur les clients.

    Args:
        df:         DataFrame brut des clients.
        df_regions: DataFrame du référentiel géographique.

    Returns:
        DataFrame clients nettoyé.
    """
    logger = logging.getLogger("mexora_etl")
    initial = len(df)
    logger.info(f"[TRANSFORM:clients] Début — {initial} lignes")

    # ================================================================
    # R1 — Déduplication sur email normalisé
    #       Règle métier : même email = même client. Garder la ligne
    #       avec la date_inscription la plus récente.
    # ================================================================
    df["email_norm"] = df["email"].str.lower().str.strip()
    df["date_inscription"] = pd.to_datetime(
        df["date_inscription"], errors="coerce"
    )
    df = df.sort_values("date_inscription").drop_duplicates(
        subset=["email_norm"], keep="last"
    )
    # Supprimer les lignes sans email du tout
    df = df.dropna(subset=["email"])
    df = df[df["email"].str.strip() != ""]
    r1_removed = initial - len(df)
    logger.info(
        f"[TRANSFORM:clients] R1 — Déduplication email : "
        f"{r1_removed} doublons supprimés "
        f"({r1_removed / max(initial, 1) * 100:.1f}%)"
    )

    # ================================================================
    # R2 — Standardisation du sexe (m / f / inconnu)
    #       Règle métier : unifier les codages hétérogènes
    #       (m/f, 1/0, Homme/Femme, male/female, h/f)
    # ================================================================
    mapping_sexe = {
        "m": "m", "male": "m", "homme": "m", "h": "m", "1": "m",
        "f": "f", "female": "f", "femme": "f", "0": "f",
    }
    before_r2 = df["sexe"].copy()
    df["sexe"] = (
        df["sexe"]
        .str.lower()
        .str.strip()
        .map(mapping_sexe)
        .fillna("inconnu")
    )
    nb_r2_mod = (before_r2 != df["sexe"]).sum()
    logger.info(
        f"[TRANSFORM:clients] R2 — Sexe : {nb_r2_mod} valeurs standardisées"
    )

    # ================================================================
    # R3 — Validation des dates de naissance
    #       Règle métier : âge entre {AGE_MIN} et {AGE_MAX} ans.
    #       Les dates invalides → NaT ; on dérive tranche_age.
    # ================================================================
    df["date_naissance"] = pd.to_datetime(df["date_naissance"], errors="coerce")
    today = pd.Timestamp(date.today())
    df["age"] = (today - df["date_naissance"]).dt.days // 365

    nb_invalides = ((df["age"] < AGE_MIN) | (df["age"] > AGE_MAX)).sum()
    df.loc[
        (df["age"] < AGE_MIN) | (df["age"] > AGE_MAX), "date_naissance"
    ] = pd.NaT
    # Recalculer l'âge après invalidation
    df["age"] = (today - df["date_naissance"]).dt.days // 365

    # Créer la tranche d'âge
    bins = [0, 18, 25, 35, 45, 55, 65, 200]
    labels = ["<18", "18-24", "25-34", "35-44", "45-54", "55-64", "65+"]
    df["tranche_age"] = pd.cut(
        df["age"].fillna(0),
        bins=bins,
        labels=labels,
        right=False,
    ).astype(str)

    # Si date_naissance est NaT → tranche_age = 'Inconnue'
    df.loc[df["date_naissance"].isna(), "tranche_age"] = "Inconnue"

    logger.info(
        f"[TRANSFORM:clients] R3 — Dates naissance : "
        f"{nb_invalides} âges invalides (hors [{AGE_MIN}, {AGE_MAX}]) → NaT"
    )

    # ================================================================
    # R4 — Validation du format email
    #       Règle métier : doit contenir @ et un domaine valide.
    #       Les emails invalides → None
    # ================================================================
    masque_invalide = ~df["email"].str.match(EMAIL_PATTERN, na=False)
    nb_email_invalide = masque_invalide.sum()
    if nb_email_invalide > 0:
        exemples = df.loc[masque_invalide, "email"].head(5).tolist()
        logger.warning(
            f"[TRANSFORM:clients] R4 — {nb_email_invalide} emails "
            f"mal formatés (ex: {exemples}) → nullifiés"
        )
    df.loc[masque_invalide, "email"] = None

    # ================================================================
    # R5 — Harmonisation des villes
    # ================================================================
    mapping_villes = _build_ville_mapping(df_regions)
    before_r5 = df["ville"].copy()
    df["ville"] = (
        df["ville"]
        .str.strip()
        .str.lower()
        .map(mapping_villes)
        .fillna("Non renseignée")
    )
    nb_r5_mod = (before_r5 != df["ville"]).sum()
    nb_r5_nr = (df["ville"] == "Non renseignée").sum()
    logger.info(
        f"[TRANSFORM:clients] R5 — Villes : {nb_r5_mod} harmonisées, "
        f"{nb_r5_nr} non reconnues → 'Non renseignée'"
    )

    # ================================================================
    # Bilan
    # ================================================================
    final = len(df)
    logger.info(
        f"[TRANSFORM:clients] BILAN : {initial} → {final} lignes "
        f"({initial - final} supprimées)"
    )
    return df
