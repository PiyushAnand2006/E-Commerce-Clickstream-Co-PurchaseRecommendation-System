"""Association Rules & Market Basket Analysis page."""

from __future__ import annotations

import streamlit as st
from dashboard.theme import card_header, echarts_xy, load_baskets, load_mining_outputs, load_warehouse_table, render_kpi_row
from src.association_mining import extract_baskets_list, mine_association_rules
from src.catalog import format_item_list

freq_df, rules_df, eval_df, _ = load_mining_outputs()
if "live_mining" in st.session_state:
    freq_df, rules_df = st.session_state["live_mining"]

with st.container(border=True):
    c1, c2, c3, c4, c5 = st.columns([1.1, 1.1, 1.1, 1.3, 0.9], vertical_alignment="bottom")
    min_sup = c1.slider("Minimum Support", 0.001, float(max(0.05, rules_df["support"].max() if not rules_df.empty else 0.05)), 0.002, 0.0005, "%.4f", key="rules_sup")
    min_conf = c2.slider("Minimum Confidence", 0.0, 1.0, 0.15, 0.05, "%.2f", key="rules_conf")
    min_lift = c3.slider("Minimum Lift", 1.0, float(max(5.0, rules_df["lift"].max() if not rules_df.empty else 5.0)), 1.0, 0.25, key="rules_lift")
    ant_query = c4.text_input("Filter by Product Name or Item ID", placeholder="e.g. Shoes or 2145...", key="rules_search")
    if c5.button("Re-run Apriori", icon=":material/play_arrow:", type="primary", width="stretch", help="Mine rules with current Support, Confidence, and Lift"):
        # shortcut: runs on top 350 items with min_support >= 0.001 to keep live UI interactive
        tx = extract_baskets_list(load_baskets(), min_basket_size=2, top_n_items=350)
        new_freq, new_rules = mine_association_rules(tx, min_support=min_sup, min_confidence=min_conf, min_lift=min_lift)
        dim_prod = load_warehouse_table("dim_product")
        cat = dict(zip(dim_prod["item_id"], zip(dim_prod["product_name"], dim_prod["category_label"])))
        if not new_freq.empty:
            new_freq["itemset_names"] = new_freq["itemset_str"].map(lambda s: format_item_list(s, cat))
        if not new_rules.empty:
            new_rules["antecedent_names"] = new_rules["antecedents"].map(lambda s: format_item_list(s, cat))
            new_rules["consequent_names"] = new_rules["consequents"].map(lambda s: format_item_list(s, cat))
        st.session_state["live_mining"] = (new_freq, new_rules)
        freq_df, rules_df = new_freq, new_rules

r_view = rules_df[(rules_df["support"] >= min_sup) & (rules_df["confidence"] >= min_conf) & (rules_df["lift"] >= min_lift)] if not rules_df.empty else rules_df
if ant_query.strip() and not r_view.empty:
    q = ant_query.strip()
    r_view = r_view[
        r_view["antecedent_names"].astype(str).str.contains(q, case=False, na=False)
        | r_view["consequent_names"].astype(str).str.contains(q, case=False, na=False)
        | r_view["antecedents"].astype(str).str.contains(q, na=False)
        | r_view["consequents"].astype(str).str.contains(q, na=False)
    ]

render_kpi_row([
    ("Frequent Itemsets", f"{len(freq_df):,}", "Apriori discovered sets", "blue"),
    ("Matching Rules", f"{len(r_view):,}", f"Out of {len(rules_df):,} total rules", "indigo"),
    ("Peak Confidence", f"{(r_view['confidence'].max() * 100 if not r_view.empty else 0):.1f}%", "Highest rule probability", "mint"),
    ("Peak Lift", f"{(r_view['lift'].max() if not r_view.empty else 0):.2f}x", "Strongest co-purchase lift", "amber"),
])
st.space("small")

col_pairs, col_eval = st.columns([1.4, 1.0])
with col_pairs, st.container(border=True):
    card_header("Top Co-Purchased Product Combinations", "Frequent multi-item bundles ranked by support")
    pairs = freq_df[freq_df["length"] >= 2].head(12).iloc[::-1] if not freq_df.empty else freq_df
    if not pairs.empty:
        name_col = "itemset_names" if "itemset_names" in pairs.columns else "itemset_str"
        echarts_xy(pairs[[name_col, "support"]], name_col, [{"type": "bar", "name": "Support", "field": "support", "itemStyle": {"color": "#2563EB"}}], horizontal=True, height=320, alt="Top frequent co-purchased product combinations")
    else:
        st.info("No multi-item frequent itemsets matched.")

with col_eval, st.container(border=True):
    card_header("Model Evaluation: Apriori vs. Baseline", "Precision@5, Recall@5, and Hit Rate@5 on held-out test baskets")
    if not eval_df.empty:
        ev = eval_df.assign(
            **{"Precision@5 (%)": (eval_df["precision_at_k"] * 100).round(2), "Recall@5 (%)": (eval_df["recall_at_k"] * 100).round(2), "Hit Rate@5 (%)": (eval_df["hit_rate_at_k"] * 100).round(2)}
        )
        echarts_xy(
            ev[["model", "Precision@5 (%)", "Recall@5 (%)", "Hit Rate@5 (%)"]], "model",
            [{"type": "bar", "name": m, "field": m} for m in ("Precision@5 (%)", "Recall@5 (%)", "Hit Rate@5 (%)")],
            y_axes=[{"type": "value", "axisLabel": {"formatter": "{value}%"}}], legend=True, height=310,
            alt="Precision@5, Recall@5, and Hit Rate@5 comparing Apriori and Popularity Baseline",
        )

st.space("small")
with st.container(border=True):
    c_hdr, c_dl = st.columns([3, 1], vertical_alignment="center")
    with c_hdr:
        card_header("Association Rules Table", "Support, Confidence, and Lift metrics for discovered product pairs")
    c_dl.download_button("Download rules CSV", data=r_view.to_csv(index=False).encode("utf-8"), file_name="association_rules_filtered.csv", mime="text/csv", width="stretch")

    if not r_view.empty:
        disp = r_view.head(250).assign(confidence_pct=lambda d: (d["confidence"] * 100).round(2))
        show_cols = [c for c in ["antecedent_names", "consequent_names", "antecedents", "consequents", "support", "confidence_pct", "lift", "leverage"] if c in disp.columns]
        st.dataframe(
            disp[show_cols],
            hide_index=True, width="stretch",
            column_config={
                "antecedent_names": st.column_config.TextColumn("If Customer Buys"),
                "consequent_names": st.column_config.TextColumn("Also Buys"),
                "antecedents": st.column_config.TextColumn("Antecedent IDs"),
                "consequents": st.column_config.TextColumn("Consequent IDs"),
                "confidence_pct": st.column_config.ProgressColumn("Confidence %", min_value=0, max_value=100, format="%.1f%%"),
            },
            alt="Discovered Apriori association rules",
        )
    else:
        st.warning("No association rules match the selected filter thresholds.")
