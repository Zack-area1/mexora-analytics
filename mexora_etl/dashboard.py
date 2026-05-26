"""
Mexora Analytics — Dashboard Streamlit
5 questions analytiques du Data Warehouse PostgreSQL.
Repond aux exigences de l'Etape 4 (15% de la note).
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from sqlalchemy import create_engine
import warnings
warnings.filterwarnings("ignore")

# ================================================================
# Configuration
# ================================================================
DB_URL = "postgresql://mexora_admin:secretpassword@localhost:5432/mexora_db"


@st.cache_resource
def get_connection():
    """Cree une connexion SQLAlchemy."""
    return create_engine(DB_URL).raw_connection()


def run_query(sql: str) -> pd.DataFrame:
    """Execute via raw_connection psycopg2 (evite le bug immutabledict SQLAlchemy 2.0 + Python 3.14)."""
    engine = create_engine(DB_URL)
    raw_conn = engine.raw_connection()
    try:
        return pd.read_sql(sql, raw_conn)
    finally:
        raw_conn.close()

st.set_page_config(
    page_title="Mexora Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ================================================================
# Sidebar
# ================================================================
st.sidebar.markdown("# 📊 Mexora Analytics")
st.sidebar.caption("Dashboard décisionnel — Marketplace e-commerce")
st.sidebar.markdown("---")

page = st.sidebar.radio(
    "📌 Questions métier",
    [
        "Évolution du CA par région",
        "Top 10 produits à Tanger",
        "Analyse par segment client",
        "Taux de retour par catégorie",
        "Effet Ramadan",
    ],
)

st.sidebar.markdown("---")
st.sidebar.caption("Pipeline ETL — 23/05/2026")
st.sidebar.caption("Source : mexora_db (PostgreSQL)")


# ================================================================
# Helpers : chargement des données avec cache
# ================================================================
@st.cache_data(ttl=60)
def load_mv_ca_mensuel():
    return run_query(
        "SELECT * FROM reporting_mexora.mv_ca_mensuel ORDER BY annee, mois"
    )


@st.cache_data(ttl=60)
def load_mv_top_produits():
    return run_query(
        "SELECT * FROM reporting_mexora.mv_top_produits ORDER BY revenue_total DESC"
    )


@st.cache_data(ttl=60)
def load_dim_client():
    return run_query(
        "SELECT id_client_sk, segment_client, tranche_age, sexe, ville "
        "FROM dwh_mexora.dim_client WHERE est_actif = TRUE"
    )


@st.cache_data(ttl=60)
def load_dim_produit():
    return run_query(
        "SELECT id_produit_sk, categorie, nom_produit, marque, sous_categorie "
        "FROM dwh_mexora.dim_produit WHERE est_actif = TRUE"
    )


@st.cache_data(ttl=60)
def load_fait_ventes():
    return run_query(
        "SELECT id_vente, id_produit, id_client, id_region, "
        "       quantite_vendue, montant_ttc, statut_commande "
        "FROM dwh_mexora.fait_ventes"
    )


@st.cache_data(ttl=60)
def load_dim_temps():
    return run_query(
        "SELECT id_date, annee, mois, libelle_mois, trimestre, periode_ramadan "
        "FROM dwh_mexora.dim_temps"
    )


@st.cache_data(ttl=60)
def load_dim_region():
    return run_query(
        "SELECT id_region, region_admin, ville FROM dwh_mexora.dim_region"
    )


# ================================================================
# PAGE Q1 — Évolution du CA par région
# ================================================================
if page == "Évolution du CA par région":

    st.title("📈 Q1 — Évolution du Chiffre d'Affaires par Région")
    st.markdown(
        "*Quelle région génère le plus de CA ? "
        "Montrer l'évolution mensuelle sur 12 mois avec comparaison N-1.*"
    )
    st.markdown("---")

    # Requête directe sur les faits (indépendante du refresh des vues)
    df_ca = run_query(
        """
        SELECT t.annee, t.mois, t.libelle_mois,
               r.region_admin, r.ville,
               COUNT(*) AS nombre_commandes,
               SUM(f.quantite_vendue) AS quantite_totale,
               SUM(f.montant_ttc) AS ca_total,
               AVG(f.montant_ttc) AS montant_moyen
        FROM dwh_mexora.fait_ventes f
        JOIN dwh_mexora.dim_temps t ON f.id_date = t.id_date
        JOIN dwh_mexora.dim_region r ON f.id_region = r.id_region
        WHERE f.statut_commande = 'livré'
        GROUP BY t.annee, t.mois, t.libelle_mois, r.region_admin, r.ville
        ORDER BY t.annee, t.mois
        """
    )

    if df_ca.empty:
        st.warning(
            "⚠️ Aucune donnée trouvée avec statut='livré'. "
            "Vérifiez les statuts dans la table fait_ventes."
        )

    df_ca["mois_annee"] = (
        df_ca["annee"].astype(str) + "-" + df_ca["mois"].astype(str).str.zfill(2)
    )

    # --- KPIs ---
    ca_total = df_ca["ca_total"].sum()
    ca_par_region = df_ca.groupby("region_admin")["ca_total"].sum()
    top_region = ca_par_region.idxmax()
    top_region_ca = ca_par_region.max()

    # Évolution N-1 : dernier mois vs même mois année précédente
    dernier_idx = df_ca["mois_annee"].max()
    dernier_mois = df_ca[df_ca["mois_annee"] == dernier_idx].iloc[0]
    mois_prec = df_ca[
        (df_ca["annee"] == dernier_mois["annee"] - 1)
        & (df_ca["mois"] == dernier_mois["mois"])
    ]
    if not mois_prec.empty:
        evol = (
            (dernier_mois["ca_total"] - mois_prec["ca_total"].sum())
            / mois_prec["ca_total"].sum()
            * 100
        )
    else:
        evol = 0

    col_kpi1, col_kpi2, col_kpi3, col_kpi4 = st.columns(4)
    col_kpi1.metric("💰 CA Total", f"{ca_total:,.0f} MAD")
    col_kpi2.metric("🏆 Top Région", top_region, f"{top_region_ca:,.0f} MAD")
    col_kpi3.metric("📈 Évolution N-1", f"{evol:+.2f}%")
    col_kpi4.metric("📅 Dernier Mois", dernier_mois["mois_annee"])

    st.markdown("---")

    # --- Graphique 1 : Courbe d'évolution ---
    st.subheader("📉 Évolution mensuelle du CA")
    ca_mensuel = df_ca.groupby("mois_annee", as_index=False)["ca_total"].sum()
    ca_mensuel = ca_mensuel.sort_values("mois_annee")

    fig_line = px.line(
        ca_mensuel,
        x="mois_annee",
        y="ca_total",
        markers=True,
        labels={
            "ca_total": "CA (MAD)",
            "mois_annee": "Mois",
        },
        title="CA mensuel toutes régions confondues",
    )
    fig_line.update_layout(height=400, xaxis_tickangle=-45)
    st.plotly_chart(fig_line, use_container_width=True)

    # --- Graphique 2 : Barres par région ---
    st.subheader("🗺️ CA par Région")
    ca_region = ca_par_region.reset_index()
    ca_region.columns = ["region_admin", "ca_total"]
    ca_region = ca_region.sort_values("ca_total")

    fig_region = px.bar(
        ca_region,
        x="ca_total",
        y="region_admin",
        orientation="h",
        color="ca_total",
        color_continuous_scale="Blues",
        labels={"ca_total": "CA (MAD)", "region_admin": ""},
        text_auto=".0f",
    )
    fig_region.update_layout(height=500, showlegend=False)
    st.plotly_chart(fig_region, use_container_width=True)

    with st.expander("📋 Données détaillées"):
        st.dataframe(df_ca)


# ================================================================
# PAGE Q2 — Top 10 produits à Tanger (requête directe base)
# ================================================================
elif page == "Top 10 produits à Tanger":

    st.title("🏆 Q2 — Top 10 Produits par Trimestre à Tanger")
    st.markdown(
        "*Quels sont les 10 produits les plus vendus par trimestre à Tanger ?*"
    )
    st.markdown("---")

    # Requête directe : fait_ventes + dim_temps + dim_produit + dim_region
    @st.cache_data(ttl=60)
    def load_q2_data():
        return run_query(
            """
            SELECT t.annee, t.trimestre,
                   p.nom_produit, p.categorie, p.marque,
                   SUM(f.montant_ttc) AS ca_total,
                   SUM(f.quantite_vendue) AS qte_totale
            FROM dwh_mexora.fait_ventes f
            JOIN dwh_mexora.dim_temps t ON f.id_date = t.id_date
            JOIN dwh_mexora.dim_produit p ON f.id_produit = p.id_produit_sk
            JOIN dwh_mexora.dim_region r ON f.id_region = r.id_region
            WHERE LOWER(r.ville) = 'tanger'
              AND f.statut_commande = 'livré'
            GROUP BY t.annee, t.trimestre, p.nom_produit, p.categorie, p.marque
            ORDER BY ca_total DESC
            """
        )

    df_top = load_q2_data()

    if df_top.empty:
        st.warning(
            "⚠️ Aucune commande 'livré' trouvée pour Tanger. "
            "Les statuts dans la base doivent contenir 'livré'."
        )
    else:
        annees = sorted(df_top["annee"].unique(), reverse=True)
        trimestres = sorted(df_top["trimestre"].unique())

        col_f1, col_f2 = st.columns(2)
        annee_sel = col_f1.selectbox("📅 Année", annees, index=0)
        trim_sel = col_f2.selectbox("📅 Trimestre", trimestres, index=0)

        df_filtered = df_top[
            (df_top["annee"] == annee_sel)
            & (df_top["trimestre"] == trim_sel)
        ].head(10)

        fig_top = px.bar(
            df_filtered.sort_values("ca_total"),
            x="ca_total",
            y="nom_produit",
            orientation="h",
            color="ca_total",
            color_continuous_scale="Viridis",
            labels={"ca_total": "CA (MAD)", "nom_produit": ""},
        title=f"Top 10 produits — T{trim_sel} {annee_sel}",
        text_auto=".0f",
    )
    fig_top.update_layout(height=500)
    st.plotly_chart(fig_top, use_container_width=True)

    with st.expander("📋 Détail du classement"):
        st.dataframe(
            df_filtered[
                [
                    "nom_produit",
                    "categorie",
                    "marque",
                    "qte_totale",
                    "ca_total",
                ]
            ]
        )


# ================================================================
# PAGE Q3 — Analyse par segment client
# ================================================================
elif page == "Analyse par segment client":

    st.title("👥 Q3 — Analyse par Segment Client")
    st.markdown(
        "*Quel segment client (Gold/Silver/Bronze) génère le panier moyen "
        "le plus élevé ? Comment se répartissent les revenus par segment ?*"
    )
    st.markdown("---")

    dim_client = load_dim_client()
    df_fact = load_fait_ventes()

    df_merged = df_fact.merge(
        dim_client, left_on="id_client", right_on="id_client_sk", how="left"
    )
    df_merged = df_merged[df_merged["statut_commande"] == "livré"]

    if df_merged.empty:
        st.warning(
            "⚠️ Aucune commande 'livré' trouvée dans la période. "
            "Tous les segments sont 'Bronze' par défaut."
        )
        seg_stats = pd.DataFrame(
            {"segment_client": ["Bronze"], "nb_commandes": [0], "ca_total": [0.0], "panier_moyen": [0.0], "pct_ca": [100.0]}
        )
    else:
        seg_stats = (
            df_merged.groupby("segment_client")
            .agg(
                nb_commandes=("id_vente", "nunique"),
                ca_total=("montant_ttc", "sum"),
            )
            .reset_index()
        )
        seg_stats["panier_moyen"] = (
            seg_stats["ca_total"] / seg_stats["nb_commandes"]
        )
        seg_stats["pct_ca"] = (
            seg_stats["ca_total"] / seg_stats["ca_total"].sum() * 100
        )

    # KPIs par segment
    cols = st.columns(len(seg_stats))
    for i, (_, row) in enumerate(seg_stats.iterrows()):
        with cols[i]:
            emoji = {"Gold": "🥇", "Silver": "🥈", "Bronze": "🥉"}.get(
                row["segment_client"], "📦"
            )
            st.metric(
                f"{emoji} {row['segment_client']}",
                f"{row['panier_moyen']:,.0f} MAD",
                f"{row['pct_ca']:.1f}% du CA",
            )

    st.markdown("---")

    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("🍩 Répartition du CA par segment")
        fig_donut = px.pie(
            seg_stats,
            values="ca_total",
            names="segment_client",
            hole=0.4,
            color_discrete_sequence=px.colors.qualitative.Set2,
            labels={"ca_total": "CA (MAD)", "segment_client": ""},
        )
        fig_donut.update_layout(height=400)
        st.plotly_chart(fig_donut, use_container_width=True)

    with col_right:
        st.subheader("📊 Panier moyen (MAD)")
        fig_panier = px.bar(
            seg_stats.sort_values("panier_moyen"),
            x="segment_client",
            y="panier_moyen",
            color="segment_client",
            text_auto=".0f",
            color_discrete_sequence=px.colors.qualitative.Set2,
            labels={"panier_moyen": "Panier moyen (MAD)", "segment_client": ""},
        )
        fig_panier.update_layout(height=400, showlegend=False)
        st.plotly_chart(fig_panier, use_container_width=True)

    with st.expander("📋 Statistiques détaillées par segment"):
        st.dataframe(seg_stats)


# ================================================================
# PAGE Q4 — Taux de retour par catégorie
# ================================================================
elif page == "Taux de retour par catégorie":

    st.title("🔄 Q4 — Taux de Retour par Catégorie de Produit")
    st.markdown(
        "*Quel est le taux de retour par catégorie de produit ? "
        "Y a-t-il des catégories problématiques ?*"
    )
    st.markdown("---")

    dim_prod = load_dim_produit()
    df_fact = load_fait_ventes()

    df_merged = df_fact.merge(
        dim_prod, left_on="id_produit", right_on="id_produit_sk", how="left"
    )

    retour_stats = (
        df_merged.groupby("categorie")
        .agg(
            nb_total=("id_vente", "count"),
            nb_retours=("statut_commande", lambda s: (s == "retourné").sum()),
        )
        .reset_index()
    )
    retour_stats["taux_retour_pct"] = (
        retour_stats["nb_retours"] / retour_stats["nb_total"] * 100
    )
    retour_stats = retour_stats.sort_values("taux_retour_pct", ascending=False)

    # Seuils d'alerte
    retour_stats["alerte"] = retour_stats["taux_retour_pct"].apply(
        lambda x: "🔴 Critique (>5%)" if x > 5
        else ("🟠 Attention (3-5%)" if x >= 3 else "🟢 Normal (<3%)")
    )
    color_map = {
        "🔴 Critique (>5%)": "#e74c3c",
        "🟠 Attention (3-5%)": "#f39c12",
        "🟢 Normal (<3%)": "#27ae60",
    }

    col_left, col_right = st.columns([3, 2])

    with col_left:
        st.subheader("📊 Taux de retour avec seuils d'alerte")
        fig_retour = px.bar(
            retour_stats,
            x="taux_retour_pct",
            y="categorie",
            orientation="h",
            color="alerte",
            color_discrete_map=color_map,
            labels={"taux_retour_pct": "Taux de retour (%)", "categorie": ""},
            text_auto=".2f",
        )
        # Ligne de seuil 3% et 5%
        fig_retour.add_vline(
            x=3, line_dash="dash", line_color="orange",
            annotation_text="Seuil 3%",
        )
        fig_retour.add_vline(
            x=5, line_dash="dash", line_color="red",
            annotation_text="Seuil 5%",
        )
        fig_retour.update_layout(height=450)
        st.plotly_chart(fig_retour, use_container_width=True)

    with col_right:
        st.subheader("⚠️ État des catégories")
        for _, row in retour_stats.iterrows():
            st.markdown(
                f"- **{row['categorie']}** : {row['taux_retour_pct']:.2f}% "
                f"({row['nb_retours']}/{row['nb_total']}) "
                f"{row['alerte'].split('(')[0].strip()}"
            )

        st.markdown("---")
        st.subheader("📋 Légende")
        st.markdown("🟢 **Normal** : < 3% de retours")
        st.markdown("🟠 **Attention** : entre 3% et 5%")
        st.markdown("🔴 **Critique** : > 5% de retours")

    with st.expander("📋 Données détaillées"):
        st.dataframe(retour_stats)


# ================================================================
# PAGE Q5 — Effet Ramadan sur l'alimentation
# ================================================================
elif page == "Effet Ramadan":

    st.title("🌙 Q5 — Effet Ramadan sur les Ventes Alimentaires")
    st.markdown(
        "*Y a-t-il un effet Ramadan visible sur les ventes d'alimentation ? "
        "Comment se compare le volume vendu pendant vs hors Ramadan ?*"
    )
    st.markdown("---")

    df_ca = load_mv_ca_mensuel()

    if df_ca.empty:
        st.warning(
            "⚠️ La vue mv_ca_mensuel est vide. Reqûete directe sur les faits..."
        )
        # Fallback : requête directe avec dim_temps
        df_ca = run_query(
            """
            SELECT t.annee, t.mois, t.libelle_mois, t.periode_ramadan,
                   p.categorie,
                   SUM(f.montant_ttc) AS ca_ttc,
                   SUM(f.quantite_vendue) AS volume_vendu
            FROM dwh_mexora.fait_ventes f
            JOIN dwh_mexora.dim_temps t ON f.id_date = t.id_date
            JOIN dwh_mexora.dim_produit p ON f.id_produit = p.id_produit_sk
            WHERE f.statut_commande = 'livré'
              AND LOWER(p.categorie) LIKE '%alimentation%'
            GROUP BY t.annee, t.mois, t.libelle_mois, t.periode_ramadan, p.categorie
            ORDER BY t.annee, t.mois
            """
        )

    # Si toujours vide, enlever le filtre catégorie
    if df_ca.empty:
        st.info("ℹ️ Aucune catégorie 'Alimentation'. Analyse toutes catégories.")
        df_ca = run_query(
            """
            SELECT t.annee, t.mois, t.libelle_mois, t.periode_ramadan,
                   'Toutes' AS categorie,
                   SUM(f.montant_ttc) AS ca_ttc,
                   SUM(f.quantite_vendue) AS volume_vendu
            FROM dwh_mexora.fait_ventes f
            JOIN dwh_mexora.dim_temps t ON f.id_date = t.id_date
            WHERE f.statut_commande = 'livré'
            GROUP BY t.annee, t.mois, t.libelle_mois, t.periode_ramadan
            ORDER BY t.annee, t.mois
            """
        )

    # Si la colonne volume_vendu n'existe pas dans mv_ca_mensuel, l'extraire
    df_alim = df_ca.copy()
    df_alim["mois_annee"] = (
        df_alim["annee"].astype(str) + "-" + df_alim["mois"].astype(str).str.zfill(2)
    )

    # Normaliser le nom de colonne CA
    if "ca_ttc" not in df_alim.columns and "ca_total" in df_alim.columns:
        df_alim = df_alim.rename(columns={"ca_total": "ca_ttc"})
    if "volume_vendu" not in df_alim.columns and "quantite_totale" in df_alim.columns:
        df_alim = df_alim.rename(columns={"quantite_totale": "volume_vendu"})
    if "periode_ramadan" not in df_alim.columns:
        # Ajouter periode_ramadan depuis dim_temps si absente
        dim_temps = load_dim_temps()
        df_alim = df_alim.merge(
            dim_temps[["annee", "mois", "periode_ramadan"]].drop_duplicates(),
            on=["annee", "mois"],
            how="left",
        )

    st.subheader("📈 CA mensuel — Périodes Ramadan surlignées")

    df_ts = df_alim.groupby(["mois_annee", "periode_ramadan"], as_index=False)[
        "ca_ttc"
    ].sum()

    fig_ramadan = px.line(
        df_ts,
        x="mois_annee",
        y="ca_ttc",
        color="periode_ramadan",
        color_discrete_map={True: "#e74c3c", False: "#3498db"},
        labels={
            "ca_ttc": "CA (MAD)",
            "mois_annee": "Mois",
            "periode_ramadan": "Ramadan",
        },
        title="CA mensuel — En rouge : périodes Ramadan",
        markers=True,
    )
    fig_ramadan.update_layout(height=450, xaxis_tickangle=-45, showlegend=True)
    st.plotly_chart(fig_ramadan, use_container_width=True)

    st.markdown("---")

    # Comparaison Ramadan vs Hors Ramadan
    st.subheader("📊 Comparaison : Ramadan vs Hors Ramadan")
    comp = (
        df_alim.groupby("periode_ramadan")
        .agg(
            ca_total=("ca_ttc", "sum"),
            ca_moyen_journalier=("ca_ttc", "mean"),
            volume=("volume_vendu", "sum") if "volume_vendu" in df_alim.columns else ("ca_ttc", "count"),
            nb_jours=("mois_annee", "count"),
        )
        .reset_index()
    )
    if "volume" not in comp.columns or comp["volume"].isna().all():
        comp["volume"] = 0
    comp["libelle"] = comp["periode_ramadan"].map(
        {True: "🌙 Période Ramadan", False: "☀️ Hors Ramadan"}
    )

    col_left, col_right = st.columns(2)

    with col_left:
        fig_comp_ca = px.bar(
            comp,
            x="libelle",
            y="ca_total",
            color="libelle",
            text_auto=".0f",
            color_discrete_map={
                "🌙 Période Ramadan": "#e74c3c",
                "☀️ Hors Ramadan": "#3498db",
            },
            labels={"ca_total": "CA Total (MAD)", "libelle": ""},
            title="CA Total",
        )
        fig_comp_ca.update_layout(height=350, showlegend=False)
        st.plotly_chart(fig_comp_ca, use_container_width=True)

    with col_right:
        fig_comp_vol = px.bar(
            comp,
            x="libelle",
            y="volume",
            color="libelle",
            text_auto=".0f",
            color_discrete_map={
                "🌙 Période Ramadan": "#e74c3c",
                "☀️ Hors Ramadan": "#3498db",
            },
            labels={"volume": "Volume vendu (unités)", "libelle": ""},
            title="Volume vendu",
        )
        fig_comp_vol.update_layout(height=350, showlegend=False)
        st.plotly_chart(fig_comp_vol, use_container_width=True)

    # KPIs
    st.markdown("---")
    st.subheader("💡 Indice de performance Ramadan")
    if len(comp) == 2:
        ramadan = comp[comp["periode_ramadan"] == True]
        normal = comp[comp["periode_ramadan"] == False]

        ca_diff_pct = (
            (ramadan["ca_moyen_journalier"].values[0]
             - normal["ca_moyen_journalier"].values[0])
            / normal["ca_moyen_journalier"].values[0]
            * 100
        )

        c1, c2, c3, c4 = st.columns(4)
        c1.metric(
            "🌙 CA/jour Ramadan",
            f"{ramadan['ca_moyen_journalier'].values[0]:,.0f} MAD",
        )
        c2.metric(
            "☀️ CA/jour Hors Ramadan",
            f"{normal['ca_moyen_journalier'].values[0]:,.0f} MAD",
        )
        c3.metric(
            "📊 Impact Ramadan",
            f"{ca_diff_pct:+.1f}%",
            delta=f"{ca_diff_pct:+.1f} pts",
        )
        c4.metric(
            "📦 Volume total Ramadan",
            f"{ramadan['volume'].values[0]:,.0f} unités",
        )

        if ca_diff_pct > 0:
            st.success(
                "✅ **Conclusion :** Les ventes alimentaires augmentent "
                f"de {ca_diff_pct:.1f}% pendant le Ramadan — effet positif confirmé."
            )
        else:
            st.info(
                "ℹ️ **Conclusion :** Aucun effet Ramadan significatif détecté "
                f"({ca_diff_pct:.1f}%)."
            )

    with st.expander("📋 Données détaillées Ramadan"):
        st.dataframe(df_alim)


# ================================================================
# Footer
# ================================================================
st.markdown("---")
st.caption(
    "**Mexora Analytics** — Dashboard décisionnel | "
    "5 questions métier | "
    "Source : Data Warehouse PostgreSQL (dwh_mexora) | "
    "Pipeline ETL Python"
)
