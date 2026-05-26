/*
=====================================================================
MEXORA ANALYTICS - Data Warehouse Creation Script
=====================================================================
Project: Building a Star Schema Data Warehouse for "Mexora" e-commerce
Environment: PostgreSQL 15+ / Docker
Schemas: staging_mexora, dwh_mexora, reporting_mexora
Creator: Data Engineer (assisting Person A - Modeler)
Date: 2026-04-27
=====================================================================
*/

-- =====================================================================
-- SECTION 1: CREATE SCHEMAS
-- =====================================================================

CREATE SCHEMA IF NOT EXISTS staging_mexora;
CREATE SCHEMA IF NOT EXISTS dwh_mexora;
CREATE SCHEMA IF NOT EXISTS reporting_mexora;

COMMENT ON SCHEMA staging_mexora IS 'Staging layer for raw data from source systems';
COMMENT ON SCHEMA dwh_mexora IS 'Data Warehouse layer with cleaned and modeled data';
COMMENT ON SCHEMA reporting_mexora IS 'Reporting layer with materialized views and aggregations';


-- =====================================================================
-- SECTION 2: DIMENSION TABLES (DWH LAYER)
-- =====================================================================

-- TABLE 1: DIM_TEMPS (Time Dimension - No SCD needed for time)
-- Granularity: One row per calendar day
-- This table should be pre-populated via Python script
CREATE TABLE IF NOT EXISTS dwh_mexora.dim_temps (
    id_date SERIAL PRIMARY KEY,
    date_complete DATE NOT NULL UNIQUE,
    jour INTEGER NOT NULL,                  -- 1-31
    mois INTEGER NOT NULL,                  -- 1-12
    trimestre INTEGER NOT NULL,             -- 1-4
    annee INTEGER NOT NULL,                 -- 2025, 2026, etc.
    libelle_mois VARCHAR(20),               -- "Janvier", "Février", etc.
    est_weekend BOOLEAN DEFAULT FALSE,
    est_ferie_maroc BOOLEAN DEFAULT FALSE,
    periode_ramadan BOOLEAN DEFAULT FALSE
);

COMMENT ON TABLE dwh_mexora.dim_temps IS 'Calendar dimension with Moroccan holidays and Ramadan markers';
COMMENT ON COLUMN dwh_mexora.dim_temps.periode_ramadan IS 'TRUE if date falls during Ramadan period';


-- TABLE 2: DIM_PRODUIT (Product Dimension - SCD Type 2)
-- SCD Type 2: Tracks historical changes in product attributes (category, brand, etc.)
-- Natural Key: id_produit_nk (comes from source system)
-- Surrogate Key: id_produit_sk (data warehouse key)
CREATE TABLE IF NOT EXISTS dwh_mexora.dim_produit (
    -- Surrogate & Natural Keys
    id_produit_sk SERIAL PRIMARY KEY,
    id_produit_nk VARCHAR(20) NOT NULL,
    
    -- Business Attributes
    nom_produit VARCHAR(255) NOT NULL,
    categorie VARCHAR(100),
    sous_categorie VARCHAR(100),
    marque VARCHAR(100),
    fournisseur VARCHAR(150),
    prix_standard DECIMAL(12,2),
    origine_pays VARCHAR(50),
    
    -- SCD Type 2 Attributes
    date_debut DATE NOT NULL DEFAULT CURRENT_DATE,
    date_fin DATE NOT NULL DEFAULT '9999-12-31',
    est_actif BOOLEAN NOT NULL DEFAULT TRUE,
    
    -- Audit
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE dwh_mexora.dim_produit IS 'Product dimension with SCD Type 2 to track historical category and brand changes';
COMMENT ON COLUMN dwh_mexora.dim_produit.id_produit_sk IS 'Surrogate key - unique in DWH';
COMMENT ON COLUMN dwh_mexora.dim_produit.id_produit_nk IS 'Natural key - identifier from source system';
COMMENT ON COLUMN dwh_mexora.dim_produit.date_debut IS 'Validity start date for this version';
COMMENT ON COLUMN dwh_mexora.dim_produit.date_fin IS 'Validity end date; 9999-12-31 means current active record';


-- TABLE 3: DIM_CLIENT (Client Dimension - SCD Type 2)
-- SCD Type 2: Tracks historical changes in segment and region
-- Natural Key: id_client_nk
-- Surrogate Key: id_client_sk
CREATE TABLE IF NOT EXISTS dwh_mexora.dim_client (
    -- Surrogate & Natural Keys
    id_client_sk SERIAL PRIMARY KEY,
    id_client_nk VARCHAR(20) NOT NULL,
    
    -- Business Attributes
    nom_complet VARCHAR(255) NOT NULL,
    tranche_age VARCHAR(20),               -- "18-25", "26-35", etc.
    sexe CHAR(1),                         -- "M" or "F"
    ville VARCHAR(100),
    region VARCHAR(100),
    segment_client VARCHAR(50),           -- "Premium", "Standard", "Economique", etc.
    canal_acquisition VARCHAR(50),        -- "Web", "Mobile", "Marketplace", etc.
    
    -- SCD Type 2 Attributes
    date_debut DATE NOT NULL DEFAULT CURRENT_DATE,
    date_fin DATE NOT NULL DEFAULT '9999-12-31',
    est_actif BOOLEAN NOT NULL DEFAULT TRUE,
    
    -- Audit
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE dwh_mexora.dim_client IS 'Client dimension with SCD Type 2 to track segment and region changes over time';
COMMENT ON COLUMN dwh_mexora.dim_client.id_client_sk IS 'Surrogate key - unique in DWH';
COMMENT ON COLUMN dwh_mexora.dim_client.id_client_nk IS 'Natural key - identifier from source system';
COMMENT ON COLUMN dwh_mexora.dim_client.date_debut IS 'Validity start date for this version';
COMMENT ON COLUMN dwh_mexora.dim_client.date_fin IS 'Validity end date; 9999-12-31 means current active record';


-- TABLE 4: DIM_REGION (Region Dimension - No SCD Type 2)
-- Regions change infrequently; kept simple for reference
CREATE TABLE IF NOT EXISTS dwh_mexora.dim_region (
    id_region SERIAL PRIMARY KEY,
    ville VARCHAR(100) NOT NULL,
    province VARCHAR(100),
    region_admin VARCHAR(100),            -- Administrative region (e.g., "Tanger-Tétouan")
    zone_geo VARCHAR(50),                 -- Geographic zone
    population_approx INTEGER,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE dwh_mexora.dim_region IS 'Geographic dimension for regions and cities in Morocco';


-- TABLE 5: DIM_LIVREUR (Delivery/Logistics Dimension)
-- Delivery personnel and logistics partners
CREATE TABLE IF NOT EXISTS dwh_mexora.dim_livreur (
    id_livreur SERIAL PRIMARY KEY,
    nom_livreur VARCHAR(200) NOT NULL,
    type_transport VARCHAR(50),           -- "Moto", "Véhicule", "À pied", "Vélo", etc.
    zone_couverture VARCHAR(200),         -- Coverage zones (comma-separated or JSON)
    est_actif BOOLEAN DEFAULT TRUE,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE dwh_mexora.dim_livreur IS 'Delivery personnel and logistics dimension';


-- =====================================================================
-- SECTION 3: FACT TABLE (DWH LAYER)
-- =====================================================================

-- FACT TABLE: FAIT_VENTES
-- Granularity: One row per order line (not per order)
-- This allows for detailed analysis of product-level sales
-- Measures: quantite_vendue (additive), montant_ttc (additive), remise_pct (non-additive)
CREATE TABLE IF NOT EXISTS dwh_mexora.fait_ventes (
    id_vente BIGSERIAL PRIMARY KEY,
    
    -- Foreign Keys (Degenerate Dimensions)
    id_date INTEGER NOT NULL,
    id_produit INTEGER NOT NULL,
    id_client INTEGER NOT NULL,
    id_region INTEGER NOT NULL,
    id_livreur INTEGER NOT NULL,
    
    -- Degenerate Dimensions (Fact-level attributes)
    num_commande VARCHAR(50),             -- Order identifier
    num_ligne_commande VARCHAR(50),       -- Line item number within order
    
    -- Measures (Facts)
    quantite_vendue INTEGER NOT NULL,
    prix_unitaire DECIMAL(12,2),
    montant_ttc DECIMAL(14,2) NOT NULL,
    remise_pct DECIMAL(5,2) DEFAULT 0.00,  -- Non-additive measure (percentage)
    
    -- Additional Context
    statut_commande VARCHAR(50),          -- "Confirmée", "Expédiée", "Livrée", "Annulée", etc.
    date_livraison_prevue DATE,
    date_livraison_reelle DATE,
    
    -- Audit
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Foreign Key Constraints
    CONSTRAINT fk_fait_ventes_dim_temps 
        FOREIGN KEY (id_date) REFERENCES dwh_mexora.dim_temps(id_date),
    CONSTRAINT fk_fait_ventes_dim_produit 
        FOREIGN KEY (id_produit) REFERENCES dwh_mexora.dim_produit(id_produit_sk),
    CONSTRAINT fk_fait_ventes_dim_client 
        FOREIGN KEY (id_client) REFERENCES dwh_mexora.dim_client(id_client_sk),
    CONSTRAINT fk_fait_ventes_dim_region 
        FOREIGN KEY (id_region) REFERENCES dwh_mexora.dim_region(id_region),
    CONSTRAINT fk_fait_ventes_dim_livreur 
        FOREIGN KEY (id_livreur) REFERENCES dwh_mexora.dim_livreur(id_livreur)
);

COMMENT ON TABLE dwh_mexora.fait_ventes IS 'Central fact table for sales analysis - Granularity: One row per order line';
COMMENT ON COLUMN dwh_mexora.fait_ventes.quantite_vendue IS 'Additive measure: can be summed across all dimensions';
COMMENT ON COLUMN dwh_mexora.fait_ventes.montant_ttc IS 'Additive measure: total amount including tax';
COMMENT ON COLUMN dwh_mexora.fait_ventes.remise_pct IS 'Non-additive measure: percentage discount (cannot be summed)';


-- =====================================================================
-- SECTION 4: INDEXES (7 Total) - PERFORMANCE OPTIMIZATION
-- =====================================================================

-- INDEX 1: Foreign Key on dim_temps (frequently used in queries)
CREATE INDEX IF NOT EXISTS idx_fait_ventes_id_date 
    ON dwh_mexora.fait_ventes(id_date);

-- INDEX 2: Foreign Key on dim_produit
CREATE INDEX IF NOT EXISTS idx_fait_ventes_id_produit 
    ON dwh_mexora.fait_ventes(id_produit);

-- INDEX 3: Foreign Key on dim_client
CREATE INDEX IF NOT EXISTS idx_fait_ventes_id_client 
    ON dwh_mexora.fait_ventes(id_client);

-- INDEX 4: Foreign Key on dim_region
CREATE INDEX IF NOT EXISTS idx_fait_ventes_id_region 
    ON dwh_mexora.fait_ventes(id_region);

-- INDEX 5: Foreign Key on dim_livreur
CREATE INDEX IF NOT EXISTS idx_fait_ventes_id_livreur 
    ON dwh_mexora.fait_ventes(id_livreur);

-- INDEX 6: Composite Index for common query patterns (monthly CA analysis)
-- Optimizes queries like: SELECT ... WHERE date AND region
CREATE INDEX IF NOT EXISTS idx_fait_ventes_date_region 
    ON dwh_mexora.fait_ventes(id_date, id_region);

-- INDEX 7: Lookup index for fast product/brand analysis
-- Optimizes queries on product attributes
CREATE INDEX IF NOT EXISTS idx_dim_produit_natural_key 
    ON dwh_mexora.dim_produit(id_produit_nk, date_fin)
    WHERE est_actif = TRUE;


-- =====================================================================
-- SECTION 5: MATERIALIZED VIEWS (REPORTING LAYER)
-- =====================================================================

-- MATERIALIZED VIEW 1: mv_ca_mensuel
-- Purpose: Monthly revenue (Chiffre d'Affaires) by administrative region
-- Refreshed daily via scheduled job
CREATE MATERIALIZED VIEW IF NOT EXISTS reporting_mexora.mv_ca_mensuel AS
SELECT 
    t.annee,
    t.mois,
    t.libelle_mois,
    r.region_admin,
    r.ville,
    COUNT(DISTINCT f.id_vente) as nombre_commandes,
    SUM(f.quantite_vendue) as quantite_totale,
    SUM(f.montant_ttc) as ca_total,
    ROUND(AVG(f.montant_ttc), 2) as montant_moyen,
    SUM(f.remise_pct * f.montant_ttc / 100) as remise_totale
FROM dwh_mexora.fait_ventes f
JOIN dwh_mexora.dim_temps t ON f.id_date = t.id_date
JOIN dwh_mexora.dim_region r ON f.id_region = r.id_region
GROUP BY t.annee, t.mois, t.libelle_mois, r.region_admin, r.ville
ORDER BY t.annee DESC, t.mois DESC, ca_total DESC;

COMMENT ON MATERIALIZED VIEW reporting_mexora.mv_ca_mensuel IS 
    'Monthly revenue aggregation by region for quick dashboard access';


-- MATERIALIZED VIEW 2: mv_top_produits
-- Purpose: Top-performing products by revenue and quantity
-- Helps identify bestsellers and underperformers
CREATE MATERIALIZED VIEW IF NOT EXISTS reporting_mexora.mv_top_produits AS
SELECT 
    p.id_produit_sk,
    p.id_produit_nk,
    p.nom_produit,
    p.categorie,
    p.sous_categorie,
    p.marque,
    COUNT(DISTINCT f.id_vente) as nombre_ventes,
    SUM(f.quantite_vendue) as quantite_totale,
    SUM(f.montant_ttc) as revenue_total,
    ROUND(AVG(f.prix_unitaire), 2) as prix_moyen,
    ROUND(SUM(f.montant_ttc) / NULLIF(SUM(f.quantite_vendue), 0), 2) as revenue_par_unite,
    ROW_NUMBER() OVER (ORDER BY SUM(f.montant_ttc) DESC) as rang_revenu
FROM dwh_mexora.fait_ventes f
JOIN dwh_mexora.dim_produit p ON f.id_produit = p.id_produit_sk
WHERE p.est_actif = TRUE  -- Only active products
GROUP BY p.id_produit_sk, p.id_produit_nk, p.nom_produit, p.categorie, 
         p.sous_categorie, p.marque
ORDER BY revenue_total DESC;

COMMENT ON MATERIALIZED VIEW reporting_mexora.mv_top_produits IS 
    'Top performing products ranked by revenue';


-- MATERIALIZED VIEW 3: mv_performance_livreurs
-- Purpose: Delivery performance metrics for logistics optimization
-- KPIs: on-time delivery rate, average delivery time, reliability
CREATE MATERIALIZED VIEW IF NOT EXISTS reporting_mexora.mv_performance_livreurs AS
SELECT 
    l.id_livreur,
    l.nom_livreur,
    l.type_transport,
    l.zone_couverture,
    COUNT(DISTINCT f.id_vente) as nombre_livraisons,
    COUNT(DISTINCT CASE 
        WHEN f.statut_commande = 'Livrée' 
        THEN f.id_vente 
    END) as livraisons_confirmees,
    ROUND(100.0 * COUNT(DISTINCT CASE 
        WHEN f.statut_commande = 'Livrée' 
        THEN f.id_vente 
    END) / NULLIF(COUNT(DISTINCT f.id_vente), 0), 2) as taux_livraison_pct,
    COUNT(DISTINCT CASE 
        WHEN f.date_livraison_reelle <= f.date_livraison_prevue 
        THEN f.id_vente 
    END) as livraisons_a_temps,
    ROUND(100.0 * COUNT(DISTINCT CASE 
        WHEN f.date_livraison_reelle <= f.date_livraison_prevue 
        THEN f.id_vente 
    END) / NULLIF(COUNT(DISTINCT f.id_vente), 0), 2) as taux_ponctualite_pct,
    SUM(f.montant_ttc) as chiffre_affaires_genere,
    ROUND(AVG(f.montant_ttc), 2) as montant_moyen_livraison
FROM dwh_mexora.fait_ventes f
JOIN dwh_mexora.dim_livreur l ON f.id_livreur = l.id_livreur
GROUP BY l.id_livreur, l.nom_livreur, l.type_transport, l.zone_couverture
ORDER BY nombre_livraisons DESC;

COMMENT ON MATERIALIZED VIEW reporting_mexora.mv_performance_livreurs IS 
    'Delivery performance KPIs including on-time delivery and fulfillment rates';


-- =====================================================================
-- SECTION 6: INDEXES ON MATERIALIZED VIEWS (Optional Performance Boost)
-- =====================================================================

-- These indexes are optional but recommended for large views
CREATE INDEX IF NOT EXISTS idx_mv_ca_mensuel_region_date 
    ON reporting_mexora.mv_ca_mensuel(region_admin, annee, mois);

CREATE INDEX IF NOT EXISTS idx_mv_top_produits_categorie 
    ON reporting_mexora.mv_top_produits(categorie, rang_revenu);

CREATE INDEX IF NOT EXISTS idx_mv_performance_livreurs_taux 
    ON reporting_mexora.mv_performance_livreurs(taux_ponctualite_pct DESC);


-- =====================================================================
-- SECTION 7: UTILITY VIEWS (Optional - for ETL Validation)
-- =====================================================================

-- Helper view to check active product versions (useful for SCD Type 2)
CREATE OR REPLACE VIEW dwh_mexora.v_produits_actifs AS
SELECT 
    id_produit_sk,
    id_produit_nk,
    nom_produit,
    categorie,
    date_debut,
    date_fin
FROM dwh_mexora.dim_produit
WHERE est_actif = TRUE AND date_fin = '9999-12-31';

COMMENT ON VIEW dwh_mexora.v_produits_actifs IS 'Currently active product versions for operational dashboards';

-- Helper view to check active client versions (useful for SCD Type 2)
CREATE OR REPLACE VIEW dwh_mexora.v_clients_actifs AS
SELECT 
    id_client_sk,
    id_client_nk,
    nom_complet,
    segment_client,
    region,
    date_debut,
    date_fin
FROM dwh_mexora.dim_client
WHERE est_actif = TRUE AND date_fin = '9999-12-31';

COMMENT ON VIEW dwh_mexora.v_clients_actifs IS 'Currently active client versions for CRM analysis';


-- =====================================================================
-- SECTION 8: CONFIGURATION & FINAL CHECKS
-- =====================================================================

-- Set proper permissions (Optional - adjust based on your team)
-- GRANT SELECT ON dwh_mexora.* TO analyst_role;
-- GRANT ALL ON reporting_mexora.* TO data_team_role;

-- Test: Verify all objects were created successfully
-- Run these queries to confirm:
-- SELECT schemaname, tablename FROM pg_tables WHERE schemaname LIKE '%mexora%';
-- SELECT schemaname, matviewname FROM pg_matviews WHERE schemaname LIKE '%mexora%';
-- SELECT schemaname, viewname FROM pg_views WHERE schemaname LIKE '%mexora%';

COMMIT;

-- =====================================================================
-- END OF SCRIPT
-- =====================================================================
-- Next Steps:
-- 1. Load reference data into DIM_TEMPS using Python (Ramadan dates, holidays)
-- 2. Load DIM_REGION with Moroccan geographic data
-- 3. Load DIM_LIVREUR with delivery partner information
-- 4. Run ETL to populate DIM_PRODUIT, DIM_CLIENT, and FAIT_VENTES
-- 5. Refresh materialized views: REFRESH MATERIALIZED VIEW reporting_mexora.mv_ca_mensuel;
-- 6. Run check_integrity.sql to validate data consistency
-- =====================================================================
