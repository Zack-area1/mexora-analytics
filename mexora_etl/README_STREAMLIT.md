# Mexora Analytics — Streamlit Dashboard

Dashboard décisionnel pour Mexora, marketplace e-commerce au Maroc.
5 questions métier analysées via le Data Warehouse PostgreSQL.



## 🚀 Installation & Lancement

### Prérequis
- Python 3.10+
- PostgreSQL 15+ (Docker ou local)
- Base de données `mexora_db` déjà créée et peuplée (voir `../create_dwh.sql`)

### 1. Installer les dépendances

```bash
cd mexora_etl
pip install -r requirements.txt
```

### 2. Lancer le dashboard

```bash
streamlit run dashboard.py
```

Le dashboard s'ouvre automatiquement sur `http://localhost:8501`.



## 🗄️ Structure des sources de données

```
PostgreSQL (localhost:5432)
└── mexora_db
    ├── dwh_mexora.dim_temps         (calendrier)
    ├── dwh_mexora.dim_produit       (produits — SCD Type 2)
    ├── dwh_mexora.dim_client        (clients — SCD Type 2)
    ├── dwh_mexora.dim_region        (régions Maroc)
    ├── dwh_mexora.dim_livreur       (livreurs)
    ├── dwh_mexora.fait_ventes       (table de faits)
    └── reporting_mexora.mv_*        (vues matérialisées)
```

---

## ⚙️ Configuration

Modifier les paramètres de connexion dans `config/settings.py` :

```python
DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "mexora_db",
    "user": "mexora_admin",
    "password": "secretpassword",
}


## 🛠️ Pipeline ETL

Si les données ne sont pas encore chargées, exécuter d'abord :

```bash
python main.py
```

Le pipeline complet :
1. **EXTRACT** → lit les fichiers CSV/JSON sources
2. **TRANSFORM** → nettoie et standardise les données
3. **BUILD** → construit les dimensions + table de faits (SCD Type 2)
4. **LOAD** → charge dans PostgreSQL
5. **VERIFY** → contrôle d'intégrité

---

## 📸 Screenshots

Voir le dossier `../screenshots/` pour les captures d'écran du dashboard.

---

*Projet Mexora Analytics — 2026*
