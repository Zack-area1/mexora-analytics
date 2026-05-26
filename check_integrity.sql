-- =====================================================================
-- MEXORA ANALYTICS - Data Integrity Check (PostgreSQL Version)
-- =====================================================================

DO $$
BEGIN
    RAISE NOTICE '=== CHECKING FOR ORPHANED RECORDS ===';
END $$;

-- CHECK 1: Orphaned time dimensions
SELECT 
    'Time Dimension' as check_type,
    COUNT(*) as orphaned_count
FROM dwh_mexora.fait_ventes f
LEFT JOIN dwh_mexora.dim_temps t ON f.id_date = t.id_date
WHERE t.id_date IS NULL;

-- CHECK 2: Orphaned product dimensions
SELECT 
    'Product Dimension' as check_type,
    COUNT(*) as orphaned_count
FROM dwh_mexora.fait_ventes f
LEFT JOIN dwh_mexora.dim_produit p ON f.id_produit = p.id_produit_sk
WHERE p.id_produit_sk IS NULL;

-- CHECK 3: Orphaned client dimensions
SELECT 
    'Client Dimension' as check_type,
    COUNT(*) as orphaned_count
FROM dwh_mexora.fait_ventes f
LEFT JOIN dwh_mexora.dim_client c ON f.id_client = c.id_client_sk
WHERE c.id_client_sk IS NULL;

-- CHECK 4: Orphaned region dimensions
SELECT 
    'Region Dimension' as check_type,
    COUNT(*) as orphaned_count
FROM dwh_mexora.fait_ventes f
LEFT JOIN dwh_mexora.dim_region r ON f.id_region = r.id_region
WHERE r.id_region IS NULL;

-- CHECK 5: Orphaned delivery dimensions
SELECT 
    'Delivery Dimension' as check_type,
    COUNT(*) as orphaned_count
FROM dwh_mexora.fait_ventes f
LEFT JOIN dwh_mexora.dim_livreur l ON f.id_livreur = l.id_livreur
WHERE l.id_livreur IS NULL;

-- CHECK 6: SCD Type 2 - Duplicate active products
SELECT 
    'Duplicate active products' as check_type,
    id_produit_nk,
    COUNT(*) as duplicate_count
FROM dwh_mexora.dim_produit
WHERE est_actif = TRUE AND date_fin = '9999-12-31'
GROUP BY id_produit_nk
HAVING COUNT(*) > 1;

-- CHECK 7: Data Quality - NULL values
SELECT 
    SUM(CASE WHEN quantite_vendue IS NULL THEN 1 ELSE 0 END) as null_qty,
    SUM(CASE WHEN montant_ttc IS NULL THEN 1 ELSE 0 END) as null_amount
FROM dwh_mexora.fait_ventes;

-- CHECK 8: Negative values
SELECT 
    COUNT(*) as invalid_records
FROM dwh_mexora.fait_ventes
WHERE quantite_vendue < 0 OR montant_ttc < 0;

-- CHECK 9: Dimension row counts
SELECT 
    'dim_temps' as table_name, COUNT(*) as row_count FROM dwh_mexora.dim_temps
UNION ALL
SELECT 'dim_produit', COUNT(*) FROM dwh_mexora.dim_produit
UNION ALL
SELECT 'dim_client', COUNT(*) FROM dwh_mexora.dim_client
UNION ALL
SELECT 'dim_region', COUNT(*) FROM dwh_mexora.dim_region
UNION ALL
SELECT 'dim_livreur', COUNT(*) FROM dwh_mexora.dim_livreur
UNION ALL
SELECT 'fait_ventes', COUNT(*) FROM dwh_mexora.fait_ventes
ORDER BY row_count DESC;

DO $$
BEGIN
    RAISE NOTICE '=== INTEGRITY CHECK COMPLETE ===';
END $$;