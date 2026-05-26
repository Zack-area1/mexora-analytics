# Mexora Analytics — Pipeline ETL

Pipeline ETL Python complet pour Mexora, marketplace e-commerce basée à Tanger.
Extrait 4 fichiers sources, nettoie les données, applique le SCD Type 2, et charge
dans un Data Warehouse PostgreSQL (schéma en étoile).

## Architecture

```
mexora_etl/
├── config/
│   └── settings.py          # Connexion DB, chemins, seuils métier
├── extract/
│   └── extractor.py         # Lecture des 4 fichiers sources (CSV, JSON)
├── transforme/
│   ├── clean_commandes.py   # 7 règles de nettoyage des commandes
│   ├── clean_clients.py     # 5 règles de nettoyage des clients
│   ├── clean_produits.py    # 3 règles de nettoyage des produits
│   └── build_dimensions.py  # 5 dimensions + table de faits + SCD Type 2
├── load/
│   └── loader.py            # Chargement PostgreSQL + vérification intégrité
├── utils/
│   └── logger.py            # Logging dual (fichier + console)
├── main.py                  # Orchestration du pipeline
├── requirements.txt         # Dépendances Python
├── rapport_transformations.md  # Documentation des règles métier
└── README.md                # Ce fichier
```

## Prérequis

- **Python 3.11+**
- **PostgreSQL 15+** (via Docker)
- Les tables DWH doivent exister (exécuter `create_dwh.sql` avant le premier run)
- Les fichiers source doivent être présents dans le dossier `DB mexora/`

## Installation

```bash
cd mexora_etl
pip install -r requirements.txt
```

## Configuration

Éditer `config/settings.py` pour adapter :

- `DB_CONFIG` : hôte, port, base, utilisateur, mot de passe PostgreSQL
- `DATA_DIR` : chemin vers les fichiers source

## Lancement

```bash
python main.py
```

Le pipeline exécute 5 phases :

1. **EXTRACT** — Lecture des 4 fichiers source
2. **TRANSFORM** — Nettoyage (15 règles documentées)
3. **BUILD** — Construction des 5 dimensions + table de faits (SCD Type 2)
4. **LOAD** — Chargement dans PostgreSQL (TRUNCATE + INSERT)
5. **VERIFY** — Contrôles d'intégrité référentielle

Les logs sont écrits dans `DB mexora/etl_mexora.log` et affichés dans la console.

## Résultats attendus

| Table | Lignes (approx.) |
|-------|:----------------:|
| `dim_temps` | 2 557 |
| `dim_region` | 10 |
| `dim_livreur` | ~500 |
| `dim_produit` | 800 (versions SCD2 actives) |
| `dim_client` | ~6 800 (versions SCD2 actives) |
| `fait_ventes` | ~48 000 |
| Durée totale | ~20-30 secondes |

## SCD Type 2

Le pipeline implémente le Slowly Changing Dimension Type 2 pour :

- **dim_produit** : changement de catégorie, prix, marque, fournisseur
- **dim_client** : changement de ville, tranche d'âge, segment

À chaque changement, l'ancienne version est fermée (`date_fin = today - 1`) et
une nouvelle version active est créée (`date_fin = 9999-12-31`).

## Dashboard

Les vues matérialisées suivantes sont disponibles pour Power BI / Metabase :

- `reporting_mexora.mv_ca_mensuel` — CA mensuel par région et catégorie
- `reporting_mexora.mv_top_produits` — Top produits par chiffre d'affaires
- `reporting_mexora.mv_performance_livreurs` — KPIs logistiques

Après chaque run ETL, rafraîchir les vues :

```sql
REFRESH MATERIALIZED VIEW reporting_mexora.mv_ca_mensuel;
REFRESH MATERIALIZED VIEW reporting_mexora.mv_top_produits;
REFRESH MATERIALIZED VIEW reporting_mexora.mv_performance_livreurs;
```
