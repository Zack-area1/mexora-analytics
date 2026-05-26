╔══════════════════════════════════════════════════════════════════════╗
║                    MEXORA ANALYTICS - POWER BI                       ║
║              ÉTAPE 4: Dashboard KPI Queries (5 Pages)                ║
║                                                                      ║
║ Purpose: SQL queries to connect Power BI to mexora_db for            ║
║          dashboard creation and visual analysis                      ║
╚══════════════════════════════════════════════════════════════════════╝


═════════════════════════════════════════════════════════════════════════
POWER BI CONNECTION SETUP
═════════════════════════════════════════════════════════════════════════

CONNECTION DETAILS:
  Server: localhost
  Database: mexora_db
  Port: 5432
  User: mexora_admin
  Password: [your_password]

IN POWER BI:
  1. Get Data → PostgreSQL
  2. Enter: localhost (server) and mexora_db (database)
  3. Use username/password from above
  4. Import or DirectQuery mode (recommended: DirectQuery for live data)


═════════════════════════════════════════════════════════════════════════
PAGE 1: ÉVOLUTION DU CHIFFRE D'AFFAIRES (Revenue Trend Analysis)
═════════════════════════════════════════════════════════════════════════

BUSINESS QUESTION:
  "How has monthly revenue evolved? What are seasonal patterns?
   Does Ramadan significantly impact sales?"

VISUAL TYPE: Line Chart (Trend over time)

SQL QUERY #1 - Monthly Revenue Trend:
────────────────────────────────────────────────────────────────────────

SELECT 
    t.annee,
    t.mois,
    CONCAT(t.libelle_mois, ' ', t.annee) as mois_annee,
    SUM(f.montant_ttc) as ca_total,
    COUNT(*) as nb_transactions,
    COUNT(DISTINCT f.id_client) as nb_clients_actifs
FROM dwh_mexora.fait_ventes f
JOIN dwh_mexora.dim_temps t ON f.id_date = t.id_date
GROUP BY t.annee, t.mois, t.libelle_mois
ORDER BY t.annee, t.mois;

POWER BI SETUP:
  X-Axis: mois_annee (chronological)
  Y-Axis: ca_total (sum)
  Legend: annee (if comparing years)
  Tooltips: nb_transactions, nb_clients_actifs


SQL QUERY #1b - Revenue by Region & Ramadan:
────────────────────────────────────────────────────────────────────────

SELECT 
    t.annee,
    t.mois,
    r.region_admin,
    t.periode_ramadan,
    SUM(f.montant_ttc) as ca_regional,
    SUM(f.quantite) as quantite_vendue
FROM dwh_mexora.fait_ventes f
JOIN dwh_mexora.dim_temps t ON f.id_date = t.id_date
JOIN dwh_mexora.dim_region r ON f.id_region = r.id_region
GROUP BY t.annee, t.mois, r.region_admin, t.periode_ramadan
ORDER BY t.annee, t.mois, ca_regional DESC;

POWER BI SETUP:
  Use for: Slicers (region, ramadan period)
  Visual: Clustered column chart
  Highlight Ramadan periods vs normal periods


═════════════════════════════════════════════════════════════════════════
PAGE 2: PANIER MOYEN (Average Basket Size Analysis)
═════════════════════════════════════════════════════════════════════════

BUSINESS QUESTION:
  "What's the average transaction value? How does it differ by
   customer segment, region, or product category?"

VISUAL TYPE: KPI Cards + Column Chart

SQL QUERY #2 - Average Basket by Customer Segment:
────────────────────────────────────────────────────────────────────────

SELECT 
    c.segment_client,
    COUNT(*) as nb_commandes,
    COUNT(DISTINCT c.id_client_sk) as nb_clients,
    SUM(f.montant_ttc) as ca_total,
    ROUND(AVG(f.montant_ttc), 2) as panier_moyen,
    ROUND(MIN(f.montant_ttc), 2) as panier_min,
    ROUND(MAX(f.montant_ttc), 2) as panier_max,
    ROUND(STDDEV(f.montant_ttc), 2) as panier_ecart_type
FROM dwh_mexora.fait_ventes f
JOIN dwh_mexora.dim_client c ON f.id_client = c.id_client_sk
WHERE c.est_actif = TRUE  -- Only current customer records
GROUP BY c.segment_client
ORDER BY panier_moyen DESC;

POWER BI SETUP:
  Visual 1 (KPI): panier_moyen (all segments average)
  Visual 2 (Column): segment_client → panier_moyen
  Visual 3 (Table): Show all metrics (nb_commandes, ca_total, etc.)


SQL QUERY #2b - Average Basket by Product Category:
────────────────────────────────────────────────────────────────────────

SELECT 
    p.categorie,
    COUNT(*) as nb_ventes,
    SUM(f.quantite) as quantite_totale,
    ROUND(AVG(f.quantite), 2) as quantite_moyenne_par_commande,
    SUM(f.montant_ttc) as ca_categorie,
    ROUND(AVG(f.montant_ttc), 2) as panier_moyen_categorie
FROM dwh_mexora.fait_ventes f
JOIN dwh_mexora.dim_produit p ON f.id_produit = p.id_produit_sk
WHERE p.est_actif = TRUE  -- Only current product records
GROUP BY p.categorie
ORDER BY ca_categorie DESC;

POWER BI SETUP:
  Visual: Stacked column (category → amount vs quantity)
  Tooltip: panier_moyen_categorie


SQL QUERY #2c - Average Basket by Region:
────────────────────────────────────────────────────────────────────────

SELECT 
    r.region_admin,
    r.zone_geo,
    COUNT(*) as nb_commandes,
    ROUND(AVG(f.montant_ttc), 2) as panier_moyen_regional,
    SUM(f.montant_ttc) as ca_regional,
    COUNT(DISTINCT f.id_client) as nb_clients_region
FROM dwh_mexora.fait_ventes f
JOIN dwh_mexora.dim_region r ON f.id_region = r.id_region
GROUP BY r.region_admin, r.zone_geo
ORDER BY panier_moyen_regional DESC;

POWER BI SETUP:
  Visual: Map (zone_geo) or Bar chart (region_admin)
  Color by: panier_moyen_regional
  Tooltip: ca_regional, nb_clients_region


═════════════════════════════════════════════════════════════════════════
PAGE 3: EFFET RAMADAN (Ramadan Impact Analysis)
═════════════════════════════════════════════════════════════════════════

BUSINESS QUESTION:
  "Does sales volume and value increase during Ramadan?
   Which products/regions benefit most from Ramadan period?"

VISUAL TYPE: Comparison Chart (Ramadan vs Non-Ramadan)

SQL QUERY #3 - Ramadan vs Normal Period Comparison:
────────────────────────────────────────────────────────────────────────

SELECT 
    t.periode_ramadan as periode,
    CASE 
        WHEN t.periode_ramadan = 1 THEN 'Période Ramadan'
        ELSE 'Période Normale'
    END as periode_label,
    COUNT(*) as nb_transactions,
    COUNT(DISTINCT f.id_client) as nb_clients,
    SUM(f.montant_ttc) as ca_total,
    ROUND(AVG(f.montant_ttc), 2) as panier_moyen,
    SUM(f.quantite) as quantite_vendue,
    ROUND(AVG(f.quantite), 2) as quantite_par_commande
FROM dwh_mexora.fait_ventes f
JOIN dwh_mexora.dim_temps t ON f.id_date = t.id_date
GROUP BY t.periode_ramadan
ORDER BY periode_ramadan DESC;

POWER BI SETUP:
  Visual: Side-by-side comparison card/table
  Highlight % increase (Ramadan vs Normal)
  Format: 2 cards showing metrics


SQL QUERY #3b - Ramadan Impact by Product Category:
────────────────────────────────────────────────────────────────────────

SELECT 
    p.categorie,
    t.periode_ramadan,
    CASE 
        WHEN t.periode_ramadan = 1 THEN 'Ramadan'
        ELSE 'Normal'
    END as periode_label,
    SUM(f.montant_ttc) as ca,
    SUM(f.quantite) as quantite,
    COUNT(*) as nb_commandes,
    ROUND(100.0 * SUM(f.montant_ttc) / 
        SUM(SUM(f.montant_ttc)) OVER (PARTITION BY p.categorie), 2) as pct_ca
FROM dwh_mexora.fait_ventes f
JOIN dwh_mexora.dim_temps t ON f.id_date = t.id_date
JOIN dwh_mexora.dim_produit p ON f.id_produit = p.id_produit_sk
WHERE p.est_actif = TRUE
GROUP BY p.categorie, t.periode_ramadan
ORDER BY ca DESC;

POWER BI SETUP:
  Visual: Grouped bar chart (category → ca, split by periode)
  Highlight: Which categories spike during Ramadan
  Example: Coffee products, dates, prayer mats likely spike


SQL QUERY #3c - Ramadan Timeline (Week-by-week if detailed):
────────────────────────────────────────────────────────────────────────

SELECT 
    t.jour,
    t.mois,
    t.periode_ramadan,
    DATE(CONCAT(t.annee, '-', LPAD(t.mois::text, 2, '0'), '-', LPAD(t.jour::text, 2, '0'))) as date_jour,
    SUM(f.montant_ttc) as ca_jour,
    COUNT(*) as nb_commandes_jour
FROM dwh_mexora.fait_ventes f
JOIN dwh_mexora.dim_temps t ON f.id_date = t.id_date
WHERE t.periode_ramadan IN (0, 1)  -- Include before/after for context
GROUP BY t.jour, t.mois, t.periode_ramadan, t.annee
ORDER BY t.annee, t.mois, t.jour;

POWER BI SETUP:
  Visual: Line chart (date_jour → ca_jour)
  Highlight: Ramadan period with different color/shading


═════════════════════════════════════════════════════════════════════════
PAGE 4: TOP PRODUITS (Best-Selling Products Analysis)
═════════════════════════════════════════════════════════════════════════

BUSINESS QUESTION:
  "Which products generate the most revenue? What's the quantity
   sold per product? Which categories dominate?"

VISUAL TYPE: Horizontal Bar Chart (Top 10)

SQL QUERY #4 - Top 15 Products by Revenue:
────────────────────────────────────────────────────────────────────────

SELECT 
    p.nom_produit,
    p.categorie,
    p.marque,
    SUM(f.montant_ttc) as revenue_total,
    SUM(f.quantite) as quantite_vendue,
    COUNT(*) as nb_ventes,
    ROUND(AVG(f.montant_ttc), 2) as prix_moyen_vente,
    ROUND(SUM(f.montant_ttc) / 
        SUM(SUM(f.montant_ttc)) OVER () * 100, 2) as pct_ca_total
FROM dwh_mexora.fait_ventes f
JOIN dwh_mexora.dim_produit p ON f.id_produit = p.id_produit_sk
WHERE p.est_actif = TRUE  -- Only current products
GROUP BY p.id_produit_sk, p.nom_produit, p.categorie, p.marque
ORDER BY revenue_total DESC
LIMIT 15;

POWER BI SETUP:
  Visual: Horizontal bar chart
  X-Axis: revenue_total
  Y-Axis: nom_produit (sorted descending)
  Color by: categorie
  Tooltip: quantite_vendue, nb_ventes, pct_ca_total


SQL QUERY #4b - Top Brands by Revenue Share:
────────────────────────────────────────────────────────────────────────

SELECT 
    p.marque,
    SUM(f.montant_ttc) as revenue_marque,
    SUM(f.quantite) as quantite_marque,
    COUNT(DISTINCT p.id_produit_sk) as nb_produits,
    ROUND(SUM(f.montant_ttc) / 
        SUM(SUM(f.montant_ttc)) OVER () * 100, 2) as pct_ca_total
FROM dwh_mexora.fait_ventes f
JOIN dwh_mexora.dim_produit p ON f.id_produit = p.id_produit_sk
WHERE p.est_actif = TRUE
GROUP BY p.marque
ORDER BY revenue_marque DESC;

POWER BI SETUP:
  Visual: Pie chart or Donut (by marque)
  Values: revenue_marque
  Legend: marque
  Tooltip: pct_ca_total


SQL QUERY #4c - Top Categories Performance Matrix:
────────────────────────────────────────────────────────────────────────

SELECT 
    p.categorie,
    p.sous_categorie,
    SUM(f.montant_ttc) as ca_categorie,
    SUM(f.quantite) as quantite,
    COUNT(DISTINCT p.id_produit_sk) as nb_produits_actifs,
    ROUND(AVG(f.montant_ttc), 2) as panier_moyen_categorie,
    ROUND(SUM(f.montant_ttc) / 
        SUM(SUM(f.montant_ttc)) OVER () * 100, 2) as pct_ca_total
FROM dwh_mexora.fait_ventes f
JOIN dwh_mexora.dim_produit p ON f.id_produit = p.id_produit_sk
WHERE p.est_actif = TRUE
GROUP BY p.categorie, p.sous_categorie
ORDER BY ca_categorie DESC;

POWER BI SETUP:
  Visual: Table with conditional formatting
  Highlight high-performing categories (red for top)


═════════════════════════════════════════════════════════════════════════
PAGE 5: PERFORMANCE LIVREURS (Delivery Partner Analytics)
═════════════════════════════════════════════════════════════════════════

BUSINESS QUESTION:
  "Which delivery partners have best performance? What metrics
   matter for logistics optimization?"

VISUAL TYPE: KPI Cards + Table

SQL QUERY #5 - Delivery Performance Metrics:
────────────────────────────────────────────────────────────────────────

SELECT 
    d.nom_livreur,
    d.type_transport,
    d.zone_couverture,
    COUNT(*) as nb_commandes_livrees,
    COUNT(DISTINCT f.id_client) as nb_clients_livres,
    SUM(f.montant_ttc) as ca_livraison,
    SUM(f.quantite) as quantite_totale,
    ROUND(AVG(f.montant_ttc), 2) as panier_moyen_par_livreur,
    ROUND(100.0 * COUNT(*) / 
        SUM(COUNT(*)) OVER () * 100, 2) as pct_commandes_total
FROM dwh_mexora.fait_ventes f
JOIN dwh_mexora.dim_livreur d ON f.id_livreur = d.id_livreur
WHERE f.statut_commande = 'Livrée'
GROUP BY d.id_livreur, d.nom_livreur, d.type_transport, d.zone_couverture
ORDER BY nb_commandes_livrees DESC;

POWER BI SETUP:
  Visual: Table (sorted by nb_commandes_livrees)
  Conditional formatting: Color by performance tier
  Highlight: Top performer (1st), bottom performer (last)


SQL QUERY #5b - Delivery Performance by Time Period:
────────────────────────────────────────────────────────────────────────

SELECT 
    d.nom_livreur,
    t.mois,
    t.libelle_mois,
    COUNT(*) as nb_commandes_mois,
    SUM(f.montant_ttc) as ca_livreur_mois,
    ROUND(SUM(f.montant_ttc) / COUNT(*), 2) as panier_moyen_mois
FROM dwh_mexora.fait_ventes f
JOIN dwh_mexora.dim_livreur d ON f.id_livreur = d.id_livreur
JOIN dwh_mexora.dim_temps t ON f.id_date = t.id_date
WHERE f.statut_commande = 'Livrée'
GROUP BY d.id_livreur, d.nom_livreur, t.mois, t.libelle_mois
ORDER BY t.mois, nb_commandes_mois DESC;

POWER BI SETUP:
  Visual: Stacked column (mois → livreur)
  Shows: Performance consistency over time
  Identifies: Seasonal patterns or peak performers


SQL QUERY #5c - Regional Delivery Coverage & Performance:
────────────────────────────────────────────────────────────────────────

SELECT 
    d.zone_couverture,
    r.region_admin,
    d.nom_livreur,
    COUNT(*) as nb_commandes,
    SUM(f.montant_ttc) as ca,
    COUNT(DISTINCT f.id_client) as nb_clients,
    ROUND(SUM(f.montant_ttc) / COUNT(*), 2) as panier_moyen
FROM dwh_mexora.fait_ventes f
JOIN dwh_mexora.dim_livreur d ON f.id_livreur = d.id_livreur
JOIN dwh_mexora.dim_region r ON f.id_region = r.id_region
WHERE f.statut_commande = 'Livrée'
GROUP BY d.zone_couverture, r.region_admin, d.id_livreur, d.nom_livreur
ORDER BY nb_commandes DESC;

POWER BI SETUP:
  Visual: Map (zone_couverture) or Matrix (zone vs livreur)
  Heatmap: Color intensity = performance


═════════════════════════════════════════════════════════════════════════
POWER BI DASHBOARD FILTERS (Slicers) - Apply to All Pages
═════════════════════════════════════════════════════════════════════════

1. TIME SLICER (Month/Year):
   Query: SELECT DISTINCT t.annee, t.mois, t.libelle_mois 
          FROM dim_temps ORDER BY annee, mois

2. REGION SLICER:
   Query: SELECT DISTINCT region_admin FROM dim_region ORDER BY 1

3. CUSTOMER SEGMENT SLICER:
   Query: SELECT DISTINCT segment_client FROM dim_client WHERE est_actif = TRUE

4. PRODUCT CATEGORY SLICER:
   Query: SELECT DISTINCT categorie FROM dim_produit WHERE est_actif = TRUE

5. RAMADAN FILTER:
   Query: SELECT DISTINCT periode_ramadan FROM dim_temps


═════════════════════════════════════════════════════════════════════════
NOTES & BEST PRACTICES
═════════════════════════════════════════════════════════════════════════

✓ Always use WHERE est_actif = TRUE for SCD Type 2 dimensions
  (ensures you're analyzing current versions, not historical)

✓ Use DATE() function for temporal aggregations
  (helps Power BI recognize date fields properly)

✓ Include COUNT(DISTINCT) for cardinality metrics
  (unique customers, products, etc.)

✓ Calculate percentages in SQL, not Power BI
  (ensures consistency across visuals)

✓ Test queries directly in PostgreSQL before importing to Power BI
  (debug issues earlier in the process)

✓ Refresh Power BI weekly (or schedule automatic refresh)
  (ensures data stays current as new sales are recorded)

═════════════════════════════════════════════════════════════════════════
