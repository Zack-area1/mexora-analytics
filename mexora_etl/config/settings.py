"""
Configuration centrale du pipeline ETL Mexora.
Tous les paramètres sont centralisés ici pour faciliter le déploiement.
"""

import os

# ============================================================
# Chemins des fichiers sources
# ============================================================
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_DIR = os.path.dirname(BASE_DIR)
DATA_DIR = os.path.join(PROJECT_DIR, "DB mexora")
LOG_DIR = os.path.join(PROJECT_DIR, "DB mexora")

SOURCE_COMMANDES = os.path.join(DATA_DIR, "commandes_mexora.csv")
SOURCE_PRODUITS  = os.path.join(DATA_DIR, "produits_mexora.json")
SOURCE_CLIENTS   = os.path.join(DATA_DIR, "clients_mexora.csv")
SOURCE_REGIONS   = os.path.join(DATA_DIR, "regions_maroc.csv")

# ============================================================
# Connexion PostgreSQL
# ============================================================
DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "mexora_db",
    "user": "mexora_admin",
    "password": "secretpassword",
}

# Connection string SQLAlchemy
DB_URL = (
    f"postgresql://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
    f"@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
)

# ============================================================
# Schémas PostgreSQL
# ============================================================
SCHEMA_DWH = "dwh_mexora"
SCHEMA_STAGING = "staging_mexora"
SCHEMA_REPORTING = "reporting_mexora"

# ============================================================
# SCD Type 2
# ============================================================
SCD_FUTURE_DATE = "9999-12-31"  # Date sentinelle = version active

# ============================================================
# Paramètres métier
# ============================================================
# Segmentation client
SEGMENT_GOLD_THRESHOLD = 15000    # MAD – CA 12 mois >= ce seuil → Gold
SEGMENT_SILVER_THRESHOLD = 5000   # MAD – CA 12 mois >= ce seuil → Silver

# Plages d'âge valides
AGE_MIN = 16
AGE_MAX = 100

# Livreur inconnu (remplace les valeurs manquantes)
LIVREUR_INCONNU_ID = "-1"
LIVREUR_INCONNU_NOM = "Livreur Inconnu"

# ============================================================
# Logging
# ============================================================
LOG_FILE = os.path.join(LOG_DIR, "etl_mexora.log")
LOG_FORMAT = "%(asctime)s — %(levelname)s — %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
