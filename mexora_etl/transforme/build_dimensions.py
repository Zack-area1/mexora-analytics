"""
Phase TRANSFORM — Construction des dimensions et de la table de faits.

Contient 6 fonctions :
  1. build_dim_temps()       — Dimension calendaire (jours fériés marocains, Ramadan)
  2. build_dim_region()      — Dimension géographique
  3. build_dim_livreur()     — Dimension logistique
  4. build_dim_produit()     — Dimension produit avec SCD Type 2
  5. build_dim_client()      — Dimension client avec SCD Type 2 (+ segmentation)
  6. build_fait_ventes()     — Table de faits avec résolution des clés de substitution
"""

import logging
from datetime import date, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import text

from config.settings import (
    SCD_FUTURE_DATE,
    SEGMENT_GOLD_THRESHOLD,
    SEGMENT_SILVER_THRESHOLD,
    LIVREUR_INCONNU_ID,
    LIVREUR_INCONNU_NOM,
    SCHEMA_DWH,
)


# ================================================================
# 1. DIM_TEMPS — Dimension calendaire
# ================================================================

# Jours fériés marocains (dates fixes + Aïd approximatifs)
FERIES_MAROC = [
    "2020-01-01",  # Nouvel An
    "2020-01-11",  # Manifeste de l'Indépendance
    "2020-05-01",  # Fête du Travail
    "2020-07-30",  # Fête du Trône
    "2020-08-14",  # Allégeance Oued Eddahab
    "2020-08-20",  # Révolution du Roi et du Peuple
    "2020-08-21",  # Fête de la Jeunesse
    "2020-11-06",  # Marche Verte
    "2020-11-18",  # Fête de l'Indépendance
    "2021-01-01", "2021-01-11", "2021-05-01", "2021-07-30",
    "2021-08-14", "2021-08-20", "2021-08-21", "2021-11-06", "2021-11-18",
    "2022-01-01", "2022-01-11", "2022-05-01", "2022-07-30",
    "2022-08-14", "2022-08-20", "2022-08-21", "2022-11-06", "2022-11-18",
    "2023-01-01", "2023-01-11", "2023-05-01", "2023-07-30",
    "2023-08-14", "2023-08-20", "2023-08-21", "2023-11-06", "2023-11-18",
    "2024-01-01", "2024-01-11", "2024-05-01", "2024-07-30",
    "2024-08-14", "2024-08-20", "2024-08-21", "2024-11-06", "2024-11-18",
    "2025-01-01", "2025-01-11", "2025-05-01", "2025-07-30",
    "2025-08-14", "2025-08-20", "2025-08-21", "2025-11-06", "2025-11-18",
    "2026-01-01", "2026-01-11", "2026-05-01", "2026-07-30",
    "2026-08-14", "2026-08-20", "2026-08-21", "2026-11-06", "2026-11-18",
]

# Périodes Ramadan (approximatives, dates lunaires)
RAMADAN_PERIODES = [
    ("2020-04-24", "2020-05-23"),
    ("2021-04-13", "2021-05-12"),
    ("2022-04-02", "2022-05-01"),
    ("2023-03-22", "2023-04-20"),
    ("2024-03-10", "2024-04-09"),
    ("2025-02-28", "2025-03-29"),
]

MOIS_LIBELLES = {
    1: "Janvier", 2: "Février", 3: "Mars", 4: "Avril",
    5: "Mai", 6: "Juin", 7: "Juillet", 8: "Août",
    9: "Septembre", 10: "Octobre", 11: "Novembre", 12: "Décembre",
}

JOURS_LIBELLES = {
    0: "Lundi", 1: "Mardi", 2: "Mercredi", 3: "Jeudi",
    4: "Vendredi", 5: "Samedi", 6: "Dimanche",
}


def build_dim_temps(
    date_debut: str = "2020-01-01",
    date_fin: str = "2026-12-31",
) -> pd.DataFrame:
    """
    Génère la dimension temporelle entre deux dates.
    Inclut : jours fériés marocains, périodes Ramadan, week-ends.

    Args:
        date_debut: Date de début (YYYY-MM-DD).
        date_fin:   Date de fin (YYYY-MM-DD).

    Returns:
        DataFrame dim_temps avec id_date INTEGER (YYYYMMDD).
    """
    logger = logging.getLogger("mexora_etl")
    logger.info(
        f"[BUILD] dim_temps : génération de {date_debut} à {date_fin}"
    )

    dates = pd.date_range(start=date_debut, end=date_fin, freq="D")

    df = pd.DataFrame({"date_complete": dates})

    # Attributs calendaires de base
    df["id_date"] = dates.strftime("%Y%m%d").astype(int)
    df["jour"] = dates.day
    df["mois"] = dates.month
    df["trimestre"] = dates.quarter
    df["annee"] = dates.year
    df["semaine"] = dates.isocalendar().week.astype(int)
    df["libelle_jour"] = dates.dayofweek.map(JOURS_LIBELLES)
    df["libelle_mois"] = dates.month.map(MOIS_LIBELLES)

    # Week-end (vendredi + samedi au Maroc, ou samedi + dimanche selon usage)
    # Ici : vendredi (4) + samedi (5) = week-end marocain
    df["est_weekend"] = dates.dayofweek.isin([4, 5])

    # Jours fériés
    df["est_ferie_maroc"] = (
        df["date_complete"].astype(str).isin(FERIES_MAROC)
    )

    # Périodes Ramadan
    df["periode_ramadan"] = False
    for debut, fin in RAMADAN_PERIODES:
        masque = (df["date_complete"] >= debut) & (df["date_complete"] <= fin)
        df.loc[masque, "periode_ramadan"] = True

    nb_feries = df["est_ferie_maroc"].sum()
    nb_ramadan = df["periode_ramadan"].sum()
    logger.info(
        f"[BUILD] dim_temps : {len(df)} jours générés — "
        f"{nb_feries} jours fériés, {nb_ramadan} jours Ramadan"
    )

    # Colonnes finales (ordre conforme à create_dwh.sql)
    return df[
        [
            "id_date",
            "jour",
            "mois",
            "trimestre",
            "annee",
            "semaine",
            "libelle_jour",
            "libelle_mois",
            "est_weekend",
            "est_ferie_maroc",
            "periode_ramadan",
        ]
    ]


# ================================================================
# 2. DIM_REGION — Dimension géographique
# ================================================================

def build_dim_region(df_regions: pd.DataFrame) -> pd.DataFrame:
    """
    Construit la dimension région à partir du référentiel officiel.

    Aligné sur la structure réelle de la base PostgreSQL :
      ville, province, region_admin, zone_geo, population_approx, code_postal

    Args:
        df_regions: DataFrame brut de regions_maroc.csv.

    Returns:
        DataFrame dim_region (sans code_ville — cette colonne n'existe pas dans la DB).
    """
    logger = logging.getLogger("mexora_etl")
    logger.info(f"[BUILD] dim_region : {len(df_regions)} régions")

    df = df_regions.copy().rename(columns={
        "nom_ville_standard": "ville",
    })

    # Colonnes qui existent dans la table PostgreSQL
    colonnes = ["ville", "province", "region_admin", "zone_geo"]

    # Renommer population → population_approx (nom exact dans la DB)
    if "population" in df.columns:
        df = df.rename(columns={"population": "population_approx"})
        colonnes.append("population_approx")

    if "code_postal" in df.columns:
        colonnes.append("code_postal")

    result = df[[c for c in colonnes if c in df.columns]].copy()
    logger.info(
        f"[BUILD] dim_region : {len(result)} lignes, colonnes = {list(result.columns)}"
    )
    return result


# ================================================================
# 3. DIM_LIVREUR — Dimension logistique
# ================================================================

def build_dim_livreur(df_commandes: pd.DataFrame) -> pd.DataFrame:
    """
    Extrait la liste des livreurs distincts depuis les commandes nettoyées.
    Crée une entrée spéciale pour le livreur inconnu.

    Aligné sur la structure réelle de la base PostgreSQL :
      nom_livreur, type_transport, zone_couverture, est_actif

    Args:
        df_commandes: DataFrame commandes nettoyé.

    Returns:
        DataFrame dim_livreur (sans id_livreur_nk — pas dans la DB).
    """
    logger = logging.getLogger("mexora_etl")

    livreurs = df_commandes["id_livreur"].dropna().unique()
    logger.info(
        f"[BUILD] dim_livreur : {len(livreurs)} livreurs distincts trouvés"
    )

    rows = []
    for lid in livreurs:
        if lid == LIVREUR_INCONNU_ID or lid == "-1":
            rows.append({
                "nom_livreur": LIVREUR_INCONNU_NOM,
                "type_transport": "Inconnu",
                "zone_couverture": "National",
                "est_actif": True,
            })
        else:
            rows.append({
                "nom_livreur": f"Livreur {lid}",
                "type_transport": "Véhicule",
                "zone_couverture": "National",
                "est_actif": True,
            })

    df = pd.DataFrame(rows)
    logger.info(f"[BUILD] dim_livreur : {len(df)} lignes construites")
    return df


# ================================================================
# 4. DIM_PRODUIT — SCD Type 2
# ================================================================

def _build_produit_lookup(
    df_produits: pd.DataFrame, engine
) -> dict:
    """
    Logique SCD Type 2 pour la dimension produit.

    Pour chaque produit source :
      - Si le produit n'existe pas → INSERT nouvelle version active.
      - Si le produit existe et a changé (catégorie, prix, marque, fournisseur) :
          → UPDATE : date_fin = yesterday, est_actif = FALSE (clôture ancienne version)
          → INSERT : nouvelle version active
      - Si inchangé → rien.

    Retourne un dict {id_produit_nk: id_produit_sk} pour le mapping du fait.

    Args:
        df_produits: DataFrame produits nettoyé.
        engine:      SQLAlchemy engine.

    Returns:
        dict: Mapping natural key → surrogate key (version active).
    """
    logger = logging.getLogger("mexora_etl")
    today = date.today()
    yesterday = today - timedelta(days=1)

    # Colonnes que l'on compare pour détecter un changement
    compare_cols = ["categorie", "sous_categorie", "marque", "fournisseur",
                    "prix_standard", "origine_pays", "nom_produit"]

    # Charger les versions actives existantes
    existing_df = pd.read_sql(
        f"SELECT * FROM {SCHEMA_DWH}.dim_produit WHERE est_actif = TRUE",
        engine,
    )

    lookup = {}
    new_rows = []
    nb_new = 0
    nb_updated = 0
    nb_unchanged = 0

    with engine.connect() as conn:
        for _, row in df_produits.iterrows():
            nk = row["id_produit"]
            existing = existing_df[existing_df["id_produit_nk"] == nk]

            if existing.empty:
                # --- Nouveau produit ---
                new_rows.append({
                    "id_produit_nk": nk,
                    "nom_produit": row.get("nom", ""),
                    "categorie": row.get("categorie", ""),
                    "sous_categorie": row.get("sous_categorie", ""),
                    "marque": row.get("marque", ""),
                    "fournisseur": row.get("fournisseur", ""),
                    "prix_standard": float(row.get("prix_catalogue", 0) or 0),
                    "origine_pays": row.get("origine_pays", ""),
                    "date_debut": today,
                    "date_fin": SCD_FUTURE_DATE,
                    "est_actif": True,
                })
                nb_new += 1
            else:
                # --- Produit existant : comparer les attributs ---
                current = existing.iloc[0]
                changed = False
                for col in compare_cols:
                    new_val = str(row.get(col, "")).strip()
                    old_val = str(current.get(col, "")).strip()
                    # Normalisation spéciale pour prix_standard
                    if col == "prix_standard":
                        new_val = float(row.get("prix_catalogue", 0) or 0)
                        old_val = float(current.get("prix_standard", 0) or 0)
                        if abs(new_val - old_val) > 0.01:
                            changed = True
                            break
                    else:
                        if new_val.lower() != old_val.lower():
                            changed = True
                            break

                if changed:
                    # Clôturer l'ancienne version
                    old_sk = int(current["id_produit_sk"])
                    conn.execute(
                        text(
                            f"UPDATE {SCHEMA_DWH}.dim_produit "
                            "SET date_fin = :yesterday, est_actif = FALSE "
                            "WHERE id_produit_sk = :sk"
                        ),
                        {"yesterday": yesterday, "sk": old_sk},
                    )
                    conn.commit()

                    # Insérer nouvelle version
                    new_rows.append({
                        "id_produit_nk": nk,
                        "nom_produit": row.get("nom", ""),
                        "categorie": row.get("categorie", ""),
                        "sous_categorie": row.get("sous_categorie", ""),
                        "marque": row.get("marque", ""),
                        "fournisseur": row.get("fournisseur", ""),
                        "prix_standard": float(row.get("prix_catalogue", 0) or 0),
                        "origine_pays": row.get("origine_pays", ""),
                        "date_debut": today,
                        "date_fin": SCD_FUTURE_DATE,
                        "est_actif": True,
                    })
                    nb_updated += 1
                    logger.debug(
                        f"[SCD2:produit] Changement détecté pour {nk} — "
                        f"nouvelle version créée"
                    )
                else:
                    nb_unchanged += 1

    # Insérer toutes les nouvelles lignes
    if new_rows:
        df_new = pd.DataFrame(new_rows)
        df_new.to_sql(
            name="dim_produit",
            con=engine,
            schema=SCHEMA_DWH,
            if_exists="append",
            index=False,
        )

    # Recharger le lookup final
    final_df = pd.read_sql(
        f"SELECT id_produit_sk, id_produit_nk FROM {SCHEMA_DWH}.dim_produit "
        "WHERE est_actif = TRUE",
        engine,
    )
    lookup = dict(zip(final_df["id_produit_nk"], final_df["id_produit_sk"]))

    logger.info(
        f"[SCD2:produit] BILAN — {nb_new} nouveaux, "
        f"{nb_updated} mis à jour (changement), {nb_unchanged} inchangés, "
        f"{len(lookup)} dans le lookup final"
    )
    return lookup


# ================================================================
# 5. DIM_CLIENT — SCD Type 2 + segmentation
# ================================================================

def _calculer_segments_clients(
    df_commandes: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calcule le segment client (Gold / Silver / Bronze) basé sur le
    chiffre d'affaires des 12 derniers mois (commandes livrées).

    Règles métier Mexora :
      Gold   : CA 12 mois >= 15 000 MAD
      Silver : CA 12 mois >=  5 000 MAD
      Bronze : CA 12 mois <   5 000 MAD

    Args:
        df_commandes: DataFrame commandes nettoyé.

    Returns:
        DataFrame [id_client, segment_client, ca_12m].
    """
    logger = logging.getLogger("mexora_etl")

    date_limite = pd.Timestamp(date.today() - timedelta(days=365))

    df_recents = df_commandes[
        (df_commandes["date_commande"] >= date_limite)
        & (df_commandes["statut"] == "livré")
    ].copy()

    if df_recents.empty:
        logger.warning(
            "[SEGMENT] Aucune commande livrée dans les 12 derniers mois — "
            "tous les clients → Bronze"
        )
        all_clients = df_commandes["id_client"].unique()
        return pd.DataFrame({
            "id_client": all_clients,
            "segment_client": "Bronze",
            "ca_12m": 0.0,
        })

    df_recents["montant_ttc"] = (
        df_recents["quantite"].astype(float)
        * df_recents["prix_unitaire"].astype(float)
    )

    ca_par_client = (
        df_recents.groupby("id_client")["montant_ttc"]
        .sum()
        .reset_index()
    )
    ca_par_client.columns = ["id_client", "ca_12m"]

    def segmenter(ca: float) -> str:
        if ca >= SEGMENT_GOLD_THRESHOLD:
            return "Gold"
        elif ca >= SEGMENT_SILVER_THRESHOLD:
            return "Silver"
        else:
            return "Bronze"

    ca_par_client["segment_client"] = ca_par_client["ca_12m"].apply(segmenter)

    nb_gold = (ca_par_client["segment_client"] == "Gold").sum()
    nb_silver = (ca_par_client["segment_client"] == "Silver").sum()
    nb_bronze = (ca_par_client["segment_client"] == "Bronze").sum()
    logger.info(
        f"[SEGMENT] Répartition — Gold: {nb_gold}, "
        f"Silver: {nb_silver}, Bronze: {nb_bronze}"
    )

    return ca_par_client[["id_client", "segment_client", "ca_12m"]]


def _build_client_lookup(
    df_clients: pd.DataFrame,
    df_segments: pd.DataFrame,
    engine,
) -> dict:
    """
    Logique SCD Type 2 pour la dimension client.

    Colonnes surveillées pour le SCD Type 2 :
      - ville, tranche_age, segment_client

    Retourne un dict {id_client_nk: id_client_sk} pour le mapping du fait.

    Args:
        df_clients:  DataFrame clients nettoyé.
        df_segments: DataFrame avec les segments (id_client, segment_client).
        engine:      SQLAlchemy engine.

    Returns:
        dict: Mapping natural key → surrogate key (version active).
    """
    logger = logging.getLogger("mexora_etl")
    today = date.today()
    yesterday = today - timedelta(days=1)

    # Fusionner les segments
    df_clients = df_clients.merge(
        df_segments, on="id_client", how="left"
    )
    df_clients["segment_client"] = df_clients["segment_client"].fillna("Bronze")

    # Colonnes surveillées
    compare_cols = ["ville", "tranche_age", "segment_client"]

    # Charger les versions actives existantes
    existing_df = pd.read_sql(
        f"SELECT * FROM {SCHEMA_DWH}.dim_client WHERE est_actif = TRUE",
        engine,
    )

    lookup = {}
    new_rows = []
    nb_new = 0
    nb_updated = 0
    nb_unchanged = 0

    with engine.connect() as conn:
        for _, row in df_clients.iterrows():
            nk = row["id_client"]
            existing = existing_df[existing_df["id_client_nk"] == nk]

            if existing.empty:
                # --- Nouveau client ---
                new_rows.append({
                    "id_client_nk": nk,
                    "nom_complet": f"{row.get('prenom', '')} {row.get('nom', '')}".strip(),
                    "tranche_age": row.get("tranche_age", "Inconnue"),
                    "sexe": row.get("sexe", "inconnu")[0].upper() if row.get("sexe") else "I",
                    "ville": row.get("ville", ""),
                    "region": row.get("ville", ""),  # sera enrichi plus tard si besoin
                    "segment_client": row.get("segment_client", "Bronze"),
                    "canal_acquisition": row.get("canal_acquisition", ""),
                    "date_debut": today,
                    "date_fin": SCD_FUTURE_DATE,
                    "est_actif": True,
                })
                nb_new += 1
            else:
                # --- Client existant : comparer ---
                current = existing.iloc[0]
                changed = False
                for col in compare_cols:
                    new_val = str(row.get(col, "")).strip().lower()
                    old_val = str(current.get(col, "")).strip().lower()
                    if new_val != old_val:
                        changed = True
                        break

                if changed:
                    old_sk = int(current["id_client_sk"])
                    conn.execute(
                        text(
                            f"UPDATE {SCHEMA_DWH}.dim_client "
                            "SET date_fin = :yesterday, est_actif = FALSE "
                            "WHERE id_client_sk = :sk"
                        ),
                        {"yesterday": yesterday, "sk": old_sk},
                    )
                    conn.commit()

                    new_rows.append({
                        "id_client_nk": nk,
                        "nom_complet": f"{row.get('prenom', '')} {row.get('nom', '')}".strip(),
                        "tranche_age": row.get("tranche_age", "Inconnue"),
                        "sexe": row.get("sexe", "inconnu")[0].upper() if row.get("sexe") else "I",
                        "ville": row.get("ville", ""),
                        "region": row.get("ville", ""),
                        "segment_client": row.get("segment_client", "Bronze"),
                        "canal_acquisition": row.get("canal_acquisition", ""),
                        "date_debut": today,
                        "date_fin": SCD_FUTURE_DATE,
                        "est_actif": True,
                    })
                    nb_updated += 1
                    logger.debug(
                        f"[SCD2:client] Changement détecté pour {nk} — "
                        f"nouvelle version créée"
                    )
                else:
                    nb_unchanged += 1

    # Insérer les nouvelles lignes
    if new_rows:
        df_new = pd.DataFrame(new_rows)
        df_new.to_sql(
            name="dim_client",
            con=engine,
            schema=SCHEMA_DWH,
            if_exists="append",
            index=False,
        )

    # Recharger le lookup final
    final_df = pd.read_sql(
        f"SELECT id_client_sk, id_client_nk FROM {SCHEMA_DWH}.dim_client "
        "WHERE est_actif = TRUE",
        engine,
    )
    lookup = dict(zip(final_df["id_client_nk"], final_df["id_client_sk"]))

    logger.info(
        f"[SCD2:client] BILAN — {nb_new} nouveaux, "
        f"{nb_updated} mis à jour (changement), {nb_unchanged} inchangés, "
        f"{len(lookup)} dans le lookup final"
    )
    return lookup


# ================================================================
# 6. FAIT_VENTES — Table de faits
# ================================================================

def build_fait_ventes(
    df_commandes: pd.DataFrame,
    dim_temps: pd.DataFrame,
    lookup_client: dict,
    lookup_produit: dict,
    dim_region: pd.DataFrame,
    dim_livreur: pd.DataFrame,
    engine,
) -> pd.DataFrame:
    """
    Assemble la table de faits FAIT_VENTES.

    Résout les clés de substitution (surrogate keys) pour les dimensions
    à évolution lente (produit, client) à l'aide des lookups SCD Type 2.

    Args:
        df_commandes:  Commandes nettoyées.
        dim_temps:     Dimension temporelle.
        lookup_client: Dict {id_client_nk → id_client_sk}.
        lookup_produit:Dict {id_produit_nk → id_produit_sk}.
        dim_region:    Dimension région.
        dim_livreur:   Dimension livreur.
        engine:        SQLAlchemy engine.

    Returns:
        DataFrame fait_ventes prêt à charger.
    """
    logger = logging.getLogger("mexora_etl")
    initial = len(df_commandes)
    logger.info(f"[BUILD] fait_ventes : {initial} lignes commandes en entrée")

    df = df_commandes.copy()

    # --- Mapping id_date ---
    # Convertir date_commande en YYYYMMDD integer
    df["date_commande_str"] = df["date_commande"].dt.strftime("%Y%m%d")
    date_map = dict(zip(
        dim_temps["id_date"].astype(str),
        dim_temps["id_date"].astype(int),
    ))
    df["id_date"] = df["date_commande_str"].map(date_map)
    nb_date_missing = df["id_date"].isna().sum()
    if nb_date_missing > 0:
        logger.warning(
            f"[BUILD] fait_ventes : {nb_date_missing} dates sans correspondance "
            f"dans dim_temps → lignes supprimées"
        )
        df = df.dropna(subset=["id_date"])
    df["id_date"] = df["id_date"].astype(int)

    # --- Mapping id_produit (surrogate key via SCD2 lookup) ---
    df["id_produit"] = df["id_produit"].map(lookup_produit)
    nb_prod_missing = df["id_produit"].isna().sum()
    if nb_prod_missing > 0:
        logger.warning(
            f"[BUILD] fait_ventes : {nb_prod_missing} produits sans "
            f"surrogate key → lignes supprimées"
        )
        df = df.dropna(subset=["id_produit"])
    df["id_produit"] = df["id_produit"].astype(int)

    # --- Mapping id_client (surrogate key via SCD2 lookup) ---
    df["id_client"] = df["id_client"].map(lookup_client)
    nb_cli_missing = df["id_client"].isna().sum()
    if nb_cli_missing > 0:
        logger.warning(
            f"[BUILD] fait_ventes : {nb_cli_missing} clients sans "
            f"surrogate key → lignes supprimées"
        )
        df = df.dropna(subset=["id_client"])
    df["id_client"] = df["id_client"].astype(int)

    # --- Mapping id_region ---
    # Construire un mapping ville → id_region
    region_map = dict(zip(dim_region["ville"].str.lower(), dim_region.index + 1))
    # Charger les vrais id_region depuis PostgreSQL si déjà chargés
    try:
        existing_regions = pd.read_sql(
            f"SELECT id_region, ville FROM {SCHEMA_DWH}.dim_region", engine
        )
        region_map = dict(zip(
            existing_regions["ville"].str.lower(),
            existing_regions["id_region"],
        ))
    except Exception:
        logger.warning(
            "[BUILD] fait_ventes : impossible de charger dim_region depuis PG, "
            "utilisation du mapping local"
        )

    df["id_region"] = (
        df["ville_livraison"].str.strip().str.lower().map(region_map)
    )
    nb_region_missing = df["id_region"].isna().sum()
    if nb_region_missing > 0:
        logger.warning(
            f"[BUILD] fait_ventes : {nb_region_missing} villes sans "
            f"région → -1"
        )
    df["id_region"] = df["id_region"].fillna(-1).astype(int)

    # --- Mapping id_livreur ---
    # Nouveau mapping via nom_livreur (id_livreur_nk n'existe plus dans la DB)
    try:
        existing_livreurs = pd.read_sql(
            f"SELECT id_livreur, nom_livreur FROM {SCHEMA_DWH}.dim_livreur",
            engine,
        )
        # Construire un mapping : nom_livreur → id_livreur
        livreur_map = dict(zip(
            existing_livreurs["nom_livreur"].str.strip().str.lower(),
            existing_livreurs["id_livreur"],
        ))
    except Exception:
        # Fallback : utiliser l'index du DataFrame local
        livreur_map = dict(zip(
            dim_livreur["nom_livreur"].str.strip().str.lower(),
            dim_livreur.index + 1,
        ))

    def _resolve_livreur(lid: str) -> int:
        if lid is None or lid == "-1" or lid == LIVREUR_INCONNU_ID:
            nom = LIVREUR_INCONNU_NOM
        else:
            nom = f"Livreur {lid}"
        return livreur_map.get(nom.strip().lower())

    df["id_livreur"] = df["id_livreur"].apply(_resolve_livreur)
    nb_liv_missing = df["id_livreur"].isna().sum()
    if nb_liv_missing > 0:
        logger.warning(
            f"[BUILD] fait_ventes : {nb_liv_missing} livreurs non mappés → "
            f"fallback id_livreur=1"
        )
        df["id_livreur"] = df["id_livreur"].fillna(1)
    df["id_livreur"] = df["id_livreur"].astype(int)

    # --- Mesures ---
    df["quantite_vendue"] = df["quantite"].astype(int)
    df["prix_unitaire_num"] = df["prix_unitaire"].astype(float)
    df["montant_ttc"] = df["quantite_vendue"] * df["prix_unitaire_num"]
    df["montant_ht"] = df["montant_ttc"] / 1.20  # TVA 20% Maroc
    df["montant_ht"] = df["montant_ht"].round(2)

    # --- Délai de livraison ---
    df["delai_livraison_jours"] = (
        (df["date_livraison"] - df["date_commande"]).dt.days
    )
    # Négatif ou null → null
    df.loc[df["delai_livraison_jours"] < 0, "delai_livraison_jours"] = None

    # --- Remise (par défaut 0) ---
    df["remise_pct"] = 0.0

    # --- Statut ---
    df["statut_commande"] = df["statut"]

    # --- Colonnes finales ---
    colonnes_fait = [
        "id_date",
        "id_produit",
        "id_client",
        "id_region",
        "id_livreur",
        "quantite_vendue",
        "montant_ht",
        "montant_ttc",
        "delai_livraison_jours",
        "remise_pct",
        "statut_commande",
    ]

    result = df[colonnes_fait].copy()
    final = len(result)
    logger.info(
        f"[BUILD] fait_ventes : {initial} → {final} lignes "
        f"({initial - final} perdues lors des résolutions de clés)"
    )
    return result
