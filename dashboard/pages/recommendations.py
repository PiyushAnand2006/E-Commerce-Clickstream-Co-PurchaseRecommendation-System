"""Co-Purchase Recommendations page."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from dashboard.theme import card_header, load_mining_outputs, load_warehouse_table
from src.recommendation import get_recommendations

dim_product = load_warehouse_table("dim_product")
_, rules_df, _, _ = load_mining_outputs()
if "live_mining" in st.session_state:
    _, rules_df = st.session_state["live_mining"]

rule_items = {i.strip() for ant in rules_df.get("antecedents", pd.Series(dtype=str)).astype(str) for i in ant.split(",") if i.strip()}
prod_df = dim_product.assign(has_rule=dim_product["item_id"].astype(str).isin(rule_items)).sort_values(["has_rule", "total_purchases", "total_views"], ascending=False)

with st.container(border=True):
    f1, f2, f3 = st.columns([1.4, 2.2, 1.0], vertical_alignment="bottom")
    mode = f1.segmented_control("Product scope", ["Products with Rules", "All Catalog (incl. Fallback)"], default="Products with Rules" if rule_items else "All Catalog (incl. Fallback)", required=True, key="rec_scope")
    scoped = prod_df[prod_df["has_rule"]] if (mode == "Products with Rules" and rule_items) else prod_df
    labels = {r.item_id: f"{r.product_name} ({r.category_label} | ID {r.item_id}, {r.total_purchases} sold)" for r in scoped.head(1000).itertuples()}
    selected_item = f2.selectbox("Choose a product", list(labels), format_func=lambda x: labels[x], key="rec_selected_item")
    top_k = f3.slider("Recommendations", 3, 5, 4, key="rec_topk")
    s1, s2 = st.columns(2)
    max_sup = max(0.05, float(rules_df["support"].max()) if not rules_df.empty else 0.05)
    min_sup = s1.slider("Min Support", 0.0, max_sup, 0.002, 0.0005, "%.4f", key="rec_min_sup")
    min_conf = s2.slider("Min Confidence", 0.0, 1.0, 0.15, 0.05, "%.2f", key="rec_min_conf")

sel_row = prod_df[prod_df["item_id"] == selected_item].iloc[0]
recs = get_recommendations(selected_item, rules_df, dim_product, top_k=top_k, min_support=min_sup, min_confidence=min_conf)
has_rule_match = any(r["match_type"] == "Association Rule" for r in recs)

st.html(
    f"""
    <div class="hero-gradient-banner" style="padding:1.2rem 1.45rem;">
        <div style="display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:1rem;">
            <div>
                <div style="font-size:0.75rem; font-weight:700; color:#1D4ED8; text-transform:uppercase;">Selected Product</div>
                <div class="hero-title" style="font-size:1.45rem;">{sel_row['product_name']}</div>
                <p class="hero-subtitle">Department: <strong>{sel_row['category_label']}</strong> | Item ID: <strong>#{sel_row['item_id']}</strong> | Avg Price: <strong>{sel_row['avg_price']:,.2f}</strong> | Units Sold: <strong>{int(sel_row['total_purchases']):,}</strong></p>
            </div>
            <div style="background:rgba(255,255,255,0.86); border:1px solid #BFDBFE; border-radius:12px; padding:0.7rem 1.05rem;">
                <div style="font-size:0.72rem; color:#475569; font-weight:600;">ENGINE MODE</div>
                <div style="font-size:0.92rem; font-weight:700; color:#1E3A8A;">{"Apriori Association Match" if has_rule_match else "Popularity Fallback Active"}</div>
            </div>
        </div>
    </div>
    """
)

st.subheader("Frequently Bought Together", anchor=False)
st.caption("Ranked by Confidence and Lift from Apriori association rules, with category-popularity fallback when no direct rules exist.")

if recs:
    for idx, (col, rec) in enumerate(zip(st.columns(len(recs)), recs), start=1):
        b_cls = "badge-high" if rec["badge"] == "High Association" else "badge-mid" if rec["badge"] in ("Strong Co-Purchase", "Popular in Category") else "badge-soft"
        pname = rec.get("recommended_product_name", f"Item #{rec['recommended_item_id']}")
        col.html(
            f'<div class="rec-card"><span class="rec-badge {b_cls}">{rec["badge"]}</span>'
            f'<div style="font-size:0.74rem; color:#64748B; font-weight:600;">Rank #{idx} - {rec["match_type"]}</div>'
            f'<div style="font-family:Outfit,sans-serif; font-size:1.12rem; font-weight:700; color:#0F172A; margin:0.2rem 0;">{pname}</div>'
            f'<div style="font-size:0.82rem; color:#334155; margin-bottom:0.65rem;">{rec["category_label"]} | ID #{rec["recommended_item_id"]}</div>'
            f'<div style="display:grid; grid-template-columns:1fr 1fr; gap:0.4rem; font-size:0.79rem; background:#F8FAFF; border:1px solid #E2E8F0; border-radius:10px; padding:0.55rem;">'
            f'<div><span style="color:#64748B;">Confidence</span><br><strong style="color:#1E3A8A;">{rec["confidence"] * 100:.1f}%</strong></div>'
            f'<div><span style="color:#64748B;">Lift</span><br><strong style="color:#047857;">{rec["lift"]:.2f}x</strong></div>'
            f'<div><span style="color:#64748B;">Support</span><br><strong>{rec["support"]:.4f}</strong></div>'
            f'<div><span style="color:#64748B;">Avg Price</span><br><strong>{rec["avg_price"]:,.0f}</strong></div></div></div>'
        )

st.space("small")
if recs:
    with st.container(border=True):
        card_header("Bundle Preview & Recommendation Details", "Simulated co-purchase bundle value and rule metrics")
        rec_df = pd.DataFrame(recs)
        bundle_labels = dict(zip(rec_df["recommended_item_id"], rec_df.get("recommended_product_name", rec_df["recommended_item_id"])))
        bundle = st.multiselect("Add recommended items to bundle preview", rec_df["recommended_item_id"].tolist(), default=rec_df["recommended_item_id"].tolist()[:2], format_func=lambda x: f"{bundle_labels.get(x, x)} (#{x})", key="rec_bundle_items")
        b_val = float(sel_row["avg_price"]) + float(rec_df[rec_df["recommended_item_id"].isin(bundle)]["avg_price"].sum())
        avg_lift = float(rec_df[rec_df["recommended_item_id"].isin(bundle)]["lift"].mean()) if bundle else 1.0
        b1, b2, b3 = st.columns(3)
        b1.metric("Items in Bundle", f"{1 + len(bundle)}")
        b2.metric("Estimated Bundle Value", f"{b_val:,.2f}")
        b3.metric("Avg Bundle Lift", f"{avg_lift:.2f}x")
        cols = [c for c in ["recommended_product_name", "recommended_item_id", "category_label", "match_type", "confidence", "lift", "support", "avg_price", "total_purchases"] if c in rec_df.columns]
        st.dataframe(rec_df[cols], hide_index=True, width="stretch", alt="Recommended co-purchase products")
