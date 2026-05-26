"""
main.py — Point d'entrée du pipeline ETL Mexora.

Orchestration complète :
  1. Initialisation du logger
  2. EXTRACT  — Lecture des 4 fichiers sources
  3. TRANSFORM — Nettoyage des 3 fichiers principaux
  4. BUILD     — Construction des 5 dimensions + table de faits (SCD Type 2)
  5. LOAD      — Chargement dans PostgreSQL
  6. VERIFY    — Contrôles d'intégrité

Usage :
  python main.py
"""

import logging
import sys
from datetime import datetime

from sqlalchemy import create_engine, text

from config.settings import DB_URL
from utils.logger import setup_logger

# Modules ETL
from extract.extractor import (
    extract_commandes,
    extract_produits,
    extract_clients,
    extract_regions,
)
from transforme.clean_commandes import transform_commandes
from transforme.clean_clients import transform_clients
from transforme.clean_produits import transform_produits
from transforme.build_dimensions import (
    build_dim_temps,
    build_dim_region,
    build_dim_livreur,
    _build_produit_lookup,
    _build_client_lookup,
    _calculer_segments_clients,
    build_fait_ventes,
)
from load.loader import (
    charger_dimension_replace,
    charger_faits_upsert,
    verifier_integrite,
)


def run_pipeline():
    """Exécute le pipeline ETL complet."""
    logger = setup_logger("mexora_etl")
    start_time = datetime.now()

    logger.info("=" * 70)
    logger.info("DÉMARRAGE PIPELINE ETL — MEXORA ANALYTICS")
    logger.info(f"Date/heure : {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 70)

    engine = None

    try:
        # ================================================================
        # 0. Connexion PostgreSQL
        # ================================================================
        logger.info("--- CONNEXION PostgreSQL ---")
        engine = create_engine(DB_URL, pool_pre_ping=True)
        with engine.connect() as conn:
            result = conn.execute(
                text("SELECT version()")
            ).scalar()
            logger.info(f"Connecté à PostgreSQL : {result.split(',')[0]}")

        # ================================================================
        # 1. PHASE EXTRACT
        # ================================================================
        logger.info("--- PHASE 1/5 : EXTRACT ---")
        df_commandes_raw = extract_commandes()
        df_produits_raw = extract_produits()
        df_clients_raw = extract_clients()
        df_regions = extract_regions()

        # ================================================================
        # 2. PHASE TRANSFORM — Nettoyage
        # ================================================================
        logger.info("--- PHASE 2/5 : TRANSFORM (Nettoyage) ---")
        df_commandes = transform_commandes(df_commandes_raw, df_regions)
        df_clients = transform_clients(df_clients_raw, df_regions)
        df_produits = transform_produits(df_produits_raw)

        # ================================================================
        # 3. PHASE BUILD — Dimensions & Faits
        # ================================================================
        logger.info("--- PHASE 3/5 : BUILD (Dimensions) ---")

        # 3a — Dimensions sans SCD (construction + chargement immédiat)
        logger.info("[BUILD] Construction dim_temps...")
        dim_temps = build_dim_temps("2020-01-01", "2026-12-31")
        charger_dimension_replace(dim_temps, "dim_temps", engine)

        logger.info("[BUILD] Construction dim_region...")
        dim_region = build_dim_region(df_regions)
        charger_dimension_replace(dim_region, "dim_region", engine)

        logger.info("[BUILD] Construction dim_livreur...")
        dim_livreur = build_dim_livreur(df_commandes)
        charger_dimension_replace(dim_livreur, "dim_livreur", engine)

        # 3b — Dimensions avec SCD Type 2
        logger.info("[BUILD] SCD Type 2 — dim_produit...")
        lookup_produit = _build_produit_lookup(df_produits, engine)

        logger.info("[BUILD] Segmentation clients...")
        df_segments = _calculer_segments_clients(df_commandes)

        logger.info("[BUILD] SCD Type 2 — dim_client...")
        lookup_client = _build_client_lookup(df_clients, df_segments, engine)

        # 3c — Table de faits
        logger.info("[BUILD] Construction fait_ventes...")
        fait_ventes = build_fait_ventes(
            df_commandes,
            dim_temps,
            lookup_client,
            lookup_produit,
            dim_region,
            dim_livreur,
            engine,
        )

        # ================================================================
        # 4. PHASE LOAD
        # ================================================================
        logger.info("--- PHASE 4/5 : LOAD ---")
        charger_faits_upsert(fait_ventes, engine)

        # ================================================================
        # 5. PHASE VERIFY
        # ================================================================
        logger.info("--- PHASE 5/5 : VERIFY ---")
        integrity_ok = verifier_integrite(engine)

        # ================================================================
        # BILAN
        # ================================================================
        duration = (datetime.now() - start_time).total_seconds()
        logger.info("=" * 70)
        logger.info(
            f"PIPELINE TERMINÉ {'AVEC SUCCÈS ✓' if integrity_ok else 'AVEC AVERTISSEMENTS ⚠'}"
        )
        logger.info(f"Durée totale : {duration:.2f} secondes")
        logger.info(f"Commandes nettoyées : {len(df_commandes)} lignes")
        logger.info(f"Produits chargés    : {len(df_produits)} lignes")
        logger.info(f"Clients chargés     : {len(df_clients)} lignes")
        logger.info(f"Faits chargés       : {len(fait_ventes)} lignes")
        logger.info(
            f"Lookup produit      : {len(lookup_produit)} clés"
        )
        logger.info(
            f"Lookup client       : {len(lookup_client)} clés"
        )
        logger.info("=" * 70)

        return True

    except Exception as e:
        logger.error("=" * 70)
        logger.error(f"ERREUR FATALE — Pipeline interrompu : {e}")
        logger.error("Traceback :", exc_info=True)
        logger.error("=" * 70)
        return False

    finally:
        if engine:
            engine.dispose()
            logger.info("Connexion PostgreSQL fermée.")


if __name__ == "__main__":
    success = run_pipeline()
    sys.exit(0 if success else 1)
