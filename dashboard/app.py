"""Main Streamlit Entrypoint for the E-Commerce Clickstream & Co-Purchase System."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from dashboard.theme import inject_light_gradient_theme, load_pipeline_summary

st.set_page_config(
    page_icon=":material/analytics:",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_light_gradient_theme()

pages = st.navigation(
    {
        "Analytics": [
            st.Page(
                "pages/overview.py",
                title="Overview",
                icon=":material/dashboard:",
                default=True,
                help="Executive overview: funnel analysis, KPIs, conversion trend, and top products.",
            ),
            st.Page(
                "pages/customer_analytics.py",
                title="Customer Analytics",
                icon=":material/group:",
                help="Session behavior, hourly clickstream activity, and customer engagement tiers.",
            ),
            st.Page(
                "pages/product_analytics.py",
                title="Product Analytics",
                icon=":material/inventory_2:",
                help="Most viewed and most purchased products with conversion rates by category.",
            ),
            st.Page(
                "pages/purchase_analytics.py",
                title="Purchase Analytics",
                icon=":material/shopping_bag:",
                help="Transaction trends, revenue cohorts, and basket size distributions.",
            ),
        ],
        "Data Mining & DW": [
            st.Page(
                "pages/association_rules.py",
                title="Association Rules",
                icon=":material/hub:",
                help="Apriori frequent itemsets, Support/Confidence/Lift rules, and Precision@5 evaluation.",
            ),
            st.Page(
                "pages/recommendations.py",
                title="Recommendations",
                icon=":material/recommend:",
                help="Interactive Frequently Bought Together engine with confidence, lift, and fallback logic.",
            ),
            st.Page(
                "pages/olap_analysis.py",
                title="OLAP Analysis",
                icon=":material/database:",
                help="Star Schema explorer and interactive Roll-up, Drill-down, Slice, and Dice queries.",
            ),
        ],
    },
    position="sidebar",
)

with st.sidebar:
    st.markdown("### Clickstream BI")
    st.caption("DMDW Analytics & Co-Purchase System")
    summary = load_pipeline_summary()
    if summary:
        with st.container(border=True):
            st.caption("Pipeline Status")
            st.markdown(
                f"**Backend:** `{summary.get('warehouse_dialect', 'sqlite').upper()}`  \n"
                f"**Rules Mined:** `{summary.get('association_rules_count', 0):,}`  \n"
                f"**Sessions:** `{summary.get('preprocessing_audit', {}).get('unique_sessions', 0):,}`"
            )
            st.caption("Yoochoose provides anonymized item IDs and categories, not product names or persistent customer identities.")

with st.container(horizontal=True, vertical_alignment="center"):
    st.title(pages.title, icon=pages.icon, anchor=False)

pages.run()
