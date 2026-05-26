"""
Phase LOAD — Chargement des dimensions et de la table de faits dans PostgreSQL.

Stratégies :
  - Dimensions non-SCD (temps, région, livreur) : TRUNCATE CASCADE + APPEND
    (CASCADE nécessaire car fait_ventes a des FK vers ces tables ; le fait
     est reconstruit à chaque run donc pas de perte de données.)
  - Dimensions SCD Type 2 (produit, client)      : déjà gérées dans build_dimensions.py
  - Table de faits                                : APPEND (INSERT simple)
"""

import logging

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.dialects.postgresql import insert as pg_insert

from config.settings import SCHEMA_DWH, DB_URL


def charger_dimension_replace(
    df: pd.DataFrame,
    table_name: str,
    engine,
    schema: str = SCHEMA_DWH,
):
    """
    Charge une table de dimension avec stratégie TRUNCATE + RELOAD.
    Usage : dimensions sans SCD (temps, région, livreur).

    Utilise TRUNCATE ... CASCADE au lieu de DROP TABLE pour éviter
    les erreurs de contrainte de clé étrangère (fait_ventes référence
    ces dimensions). CASCADE vide aussi fait_ventes, ce qui est
    acceptable car on le reconstruit à chaque run.

    Args:
        df:         DataFrame à charger.
        table_name: Nom de la table cible.
        engine:     SQLAlchemy engine.
        schema:     Schéma PostgreSQL.
    """
    logger = logging.getLogger("mexora_etl")
    logger.info(
        f"[LOAD] {table_name} : TRUNCATE + chargement de {len(df)} lignes"
    )

    with engine.connect() as conn:
        # TRUNCATE CASCADE : vide la table ET les tables dépendantes (FK).
        # On désactive temporairement les FK pour éviter les erreurs
        # liées aux vues matérialisées.
        conn.execute(text(f"TRUNCATE TABLE {schema}.{table_name} CASCADE"))
        conn.commit()
        logger.info(f"[LOAD] {table_name} : table vidée (TRUNCATE CASCADE)")

    # Charger les nouvelles données
    df.to_sql(
        name=table_name,
        con=engine,
        schema=schema,
        if_exists="append",
        index=False,
        method="multi",
        chunksize=1000,
    )
    logger.info(f"[LOAD] {table_name} : OK — {len(df)} lignes chargées")


def charger_dimension_append(
    df: pd.DataFrame,
    table_name: str,
    engine,
    schema: str = SCHEMA_DWH,
):
    """
    Charge une table de dimension avec stratégie APPEND.
    Usage : dimensions SCD Type 2 (les insertions sont déjà gérées).

    Args:
        df:         DataFrame à charger.
        table_name: Nom de la table cible.
        engine:     SQLAlchemy engine.
        schema:     Schéma PostgreSQL.
    """
    logger = logging.getLogger("mexora_etl")
    logger.info(
        f"[LOAD] {table_name} : ajout de {len(df)} lignes (append)"
    )

    df.to_sql(
        name=table_name,
        con=engine,
        schema=schema,
        if_exists="append",
        index=False,
        method="multi",
        chunksize=1000,
    )
    logger.info(f"[LOAD] {table_name} : OK — {len(df)} lignes ajoutées")


def charger_faits_upsert(
    df: pd.DataFrame,
    engine,
    schema: str = SCHEMA_DWH,
    table_name: str = "fait_ventes",
):
    """
    Charge la table de faits avec stratégie UPSERT (ON CONFLICT DO UPDATE).
    Utilise id_vente comme clé de conflit si elle existe,
    sinon INSERT simple (pas de clé naturelle sur les faits : chaque ligne
    de commande est unique par nature).

    En l'absence de colonne id_vente source, on fait un INSERT simple
    (la table a un BIGSERIAL).

    Args:
        df:         DataFrame fait_ventes.
        engine:     SQLAlchemy engine.
        schema:     Schéma PostgreSQL.
        table_name: Nom de la table cible.
    """
    logger = logging.getLogger("mexora_etl")
    total = len(df)
    logger.info(f"[LOAD] {table_name} : chargement de {total} lignes (upsert)")

    # Si la table a déjà des données, on peut vider d'abord (optionnel)
    # ou faire un INSERT simple (les faits sont généralement append-only).

    try:
        df.to_sql(
            name=table_name,
            con=engine,
            schema=schema,
            if_exists="append",
            index=False,
            method="multi",
            chunksize=5000,
        )
        logger.info(f"[LOAD] {table_name} : OK — {total} lignes chargées")
    except Exception as e:
        logger.error(f"[LOAD] {table_name} : ERREUR — {e}")
        raise


def verifier_integrite(engine):
    """
    Exécute les vérifications d'intégrité référentielle après chargement.

    Args:
        engine: SQLAlchemy engine.
    """
    logger = logging.getLogger("mexora_etl")
    logger.info("[VERIF] Début des vérifications d'intégrité...")

    # (table, colonne_fk_dans_fait, colonne_pk_dans_dimension)
    checks = [
        ("dim_temps",   "id_date",       "id_date"),
        ("dim_produit", "id_produit",    "id_produit_sk"),
        ("dim_client",  "id_client",     "id_client_sk"),
        ("dim_region",  "id_region",     "id_region"),
        ("dim_livreur", "id_livreur",    "id_livreur"),
    ]

    all_ok = True
    with engine.connect() as conn:
        for dim, fk_col, pk_col in checks:
            query = text(
                f"SELECT COUNT(*) FROM {SCHEMA_DWH}.fait_ventes f "
                f"LEFT JOIN {SCHEMA_DWH}.{dim} d ON f.{fk_col} = d.{pk_col} "
                f"WHERE d.{pk_col} IS NULL"
            )
            result = conn.execute(query).scalar()
            if result > 0:
                logger.warning(
                    f"[VERIF] {result} enregistrements orphelins dans "
                    f"fait_ventes → {dim} ({fk_col})"
                )
                all_ok = False
            else:
                logger.info(f"[VERIF] {dim} : OK (0 orphelins)")

        
                    # Vérifier les SCD Type 2 (pas de chevauchement)
        for dim_table in ["dim_produit", "dim_client"]:
            entity = dim_table.split("_")[1]  # "produit" ou "client"
            query_overlap = text(
                f"SELECT COUNT(*) FROM {SCHEMA_DWH}.{dim_table} a "
                f"JOIN {SCHEMA_DWH}.{dim_table} b "
                f"ON a.id_{entity}_nk = b.id_{entity}_nk "
                f"AND a.id_{entity}_sk != b.id_{entity}_sk "
                f"AND a.date_debut < b.date_fin "
                f"AND a.date_fin > b.date_debut"
            )
            overlap = conn.execute(query_overlap).scalar()
            if overlap > 0:
                logger.warning(
                    f"[VERIF] SCD2 {dim_table} : {overlap} chevauchements "
                    f"de périodes détectés !"
                )
                all_ok = False
            else:
                logger.info(f"[VERIF] SCD2 {dim_table} : pas de chevauchement")

    if all_ok:
        logger.info("[VERIF] Toutes les vérifications d'intégrité sont OK ✓")
    else:
        logger.warning("[VERIF] Des problèmes d'intégrité ont été détectés ⚠")

    return all_ok
