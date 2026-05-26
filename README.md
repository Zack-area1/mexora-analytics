# Mexora Analytics — Data Warehouse E-Commerce

Projet complet d'entrepôt de données pour Mexora, marketplace e-commerce basée à Tanger (Maroc).

## 🔍 Aperçu

| Composant | Description |
|-----------|-------------|
| **script.sql** | Script DDL complet — 3 schémas, 5 dimensions, 1 table de faits, 3 vues matérialisées |
| **check_integrity.sql** | 16 requêtes de validation (orphelins, SCD Type 2, qualité des données) |
| **schema_ER.png** | Diagramme en étoile (modèle relationnel) |
| **screenshots/** | Captures d'écran de validation (schéma, FK, vues matérialisées, intégrité) |
| **mexora_etl/** | Pipeline ETL Python (extraction → transformation → chargement) |
| **dashboard.py** | Dashboard Streamlit interactif (5 questions métier) |
| **DB mexora/** | Fichiers source (CSV, JSON) — données de test |

## 🗄️ Architecture en Étoile

```
                    ┌─────────────┐
                    │  dim_temps  │
                    └──────┬──────┘
                           │
    ┌─────────────┐       │       ┌─────────────┐
    │ dim_produit │───────┼───────│ dim_client  │
    └──────┬──────┘       │       └──────┬──────┘
           │         ┌────┴────┐        │
           └─────────┤fait_ventes├───────┘
                     └────┬────┘
           ┌──────────────┼──────────────┐
    ┌──────┴──────┐      │      ┌───────┴──────┐
    │ dim_region  │      │      │ dim_livreur  │
    └─────────────┘      │      └──────────────┘
```

- **1 table de faits** : `fait_ventes` — granularité : une ligne par commande
- **5 dimensions** : temps, produit (SCD Type 2), client (SCD Type 2), région, livreur
- **3 vues matérialisées** : CA mensuel, top produits, performance livreurs

## 🚀 Mise en route rapide

### 1. Base de données

```bash
# Démarrer PostgreSQL via Docker
docker run --name mexora-postgres -e POSTGRES_PASSWORD=secretpassword \
  -e POSTGRES_USER=mexora_admin -e POSTGRES_DB=mexora_db -p 5432:5432 -d postgres:15
```

### 2. Créer les tables

Dans DBeaver, exécuter `script.sql`.

### 3. Charger les données

```bash
cd mexora_etl
pip install -r requirements.txt
python main.py
```

### 4. Lancer le dashboard

```bash
streamlit run mexora_etl/dashboard.py
```

## 📸 Captures d'écran (preuves)

Voir le dossier `screenshots/` :
- `01_Schema_Tree.png` — Arborescence complète des objets
- `02_Fait_Ventes_Structure.png` — Structure + clés étrangères
- `03a/b/c_View_*.png` — Définitions des 3 vues matérialisées
- `04_Integrity_Check_Results.txt` — Résultats des contrôles d'intégrité

## 📊 Dashboard Streamlit

5 questions métier analysées :
1. Évolution du CA par région
2. Top 10 produits à Tanger par trimestre
3. Analyse par segment client (Gold/Silver/Bronze)
4. Taux de retour par catégorie
5. Effet Ramadan sur l'alimentaire

## 🛠️ Stack technique

| Couche | Technologie |
|--------|-------------|
| Base de données | PostgreSQL 15+ (Docker) |
| ETL | Python (pandas, SQLAlchemy) |
| Dashboard | Streamlit + Plotly |
| SQL | DBeaver (client) |

---

*Projet Mexora Analytics — INSEA — 2026*
