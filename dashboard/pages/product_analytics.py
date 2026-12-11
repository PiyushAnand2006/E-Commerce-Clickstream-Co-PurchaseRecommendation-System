"""Product Analytics page."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from dashboard.theme import card_header, echarts_xy, load_warehouse_table, render_kpi_row

dim_product = load_warehouse_table("dim_product")

with st.container(border=True):
    f1, f2, f3 = st.columns([2, 2, 1], vertical_alignment="bottom")
    sel_cats = f1.multiselect("Filter categories", sorted(dim_product["category_label"].dropna().unique()), placeholder="All categories", key="prod_cats")
    search_item = f2.text_input("Search by Product Name or Item ID", placeholder="e.g. Earbuds or 2145...", key="prod_search")
    top_n = f3.slider("Top N items", 5, 25, 10, key="prod_topn")

prod_df = dim_product[dim_product["category_label"].isin(sel_cats)] if sel_cats else dim_product.copy()
if search_item.strip():
    q = search_item.strip()
    prod_df = prod_df[
        prod_df["product_name"].astype(str).str.contains(q, case=False, na=False)
        | prod_df["item_id"].astype(str).str.contains(q, na=False)
    ]

prod_df = prod_df.assign(
    conversion_pct=(prod_df["total_purchases"] / prod_df["total_views"].replace(0, pd.NA) * 100).fillna(0).clip(upper=100).round(2),
    est_revenue=(prod_df["avg_price"] * prod_df["total_purchases"]).round(2),
)

tv = prod_df.nlargest(1, "total_views")
tb = prod_df.nlargest(1, "total_purchases")
render_kpi_row([
    ("Unique Products", f"{len(prod_df):,}", f"{prod_df['category_label'].nunique()} active departments", "blue"),
    ("Most Viewed Product", str(tv["product_name"].iloc[0]) if not tv.empty else "-", f"{int(tv['total_views'].iloc[0]) if not tv.empty else 0:,} views (ID {tv['item_id'].iloc[0] if not tv.empty else '-'})", "indigo"),
    ("Most Purchased Product", str(tb["product_name"].iloc[0]) if not tb.empty else "-", f"{int(tb['total_purchases'].iloc[0]) if not tb.empty else 0:,} units (ID {tb['item_id'].iloc[0] if not tb.empty else '-'})", "mint"),
    ("Avg Item Conversion", f"{prod_df.loc[prod_df['total_views'] > 0, 'conversion_pct'].mean() if not prod_df.empty else 0:.2f}%", "Views to purchases", "amber"),
])
st.space("small")

c1, c2 = st.columns(2)
for col, metric, title, color in [
    (c1, "total_views", f"Top {top_n} Most Viewed Products", "#2563EB"),
    (c2, "total_purchases", f"Top {top_n} Most Purchased Products", "#10B981"),
]:
    with col, st.container(border=True):
        card_header(title)
        sub = prod_df.nlargest(top_n, metric).assign(item_label=lambda d: d["product_name"].astype(str)).iloc[::-1]
        echarts_xy(sub[["item_label", metric]], "item_label", [{"type": "bar", "field": metric, "itemStyle": {"color": color}}], horizontal=True, height=max(260, 60 + 24 * len(sub)), alt=title)

st.space("small")
with st.container(border=True):
    card_header("Product Catalog Explorer", "Full view, purchase, price, and conversion breakdown")
    st.dataframe(
        prod_df.sort_values(["total_purchases", "total_views"], ascending=False).head(200)[
            ["product_name", "item_id", "category_label", "avg_price", "total_views", "total_purchases", "est_revenue", "conversion_pct"]
        ],
        hide_index=True, width="stretch",
        column_config={
            "product_name": st.column_config.TextColumn("Product Name"),
            "item_id": st.column_config.TextColumn("Item ID"),
            "category_label": st.column_config.TextColumn("Department"),
            "conversion_pct": st.column_config.ProgressColumn("Conversion %", min_value=0, max_value=100, format="%.1f%%"),
        },
        alt="Product catalog performance metrics table",
    )
