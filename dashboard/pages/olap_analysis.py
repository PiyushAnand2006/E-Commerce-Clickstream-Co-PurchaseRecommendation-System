"""OLAP Analysis, Star Schema & Data Quality page."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from dashboard.theme import card_header, echarts_xy, load_olap_result, load_pipeline_summary, load_warehouse_table

dim_product = load_warehouse_table("dim_product")
dim_time = load_warehouse_table("dim_time")
summary = load_pipeline_summary()
audit = summary.get("preprocessing_audit", {})
wh_counts = summary.get("warehouse_counts", {})

col_schema, col_audit = st.columns([1.3, 1.0])
with col_schema, st.container(border=True):
    card_header("Star Schema Architecture (ecommerce_dw)", "Central fact tables linked to four conformed dimensions")
    st.mermaid_chart(
        """
        erDiagram
            DIM_SESSION ||--o{ FACT_CLICKSTREAM : tracks
            DIM_PRODUCT ||--o{ FACT_CLICKSTREAM : describes
            DIM_TIME ||--o{ FACT_CLICKSTREAM : timestamps
            DIM_EVENT ||--o{ FACT_CLICKSTREAM : classifies
            DIM_SESSION ||--o{ FACT_TRANSACTION : purchases
            DIM_PRODUCT ||--o{ FACT_TRANSACTION : purchased_item
            DIM_TIME ||--o{ FACT_TRANSACTION : order_date
        """,
        alt="Star schema ER diagram showing fact_clickstream and fact_transaction linked to four dimensions",
    )

with col_audit, st.container(border=True):
    card_header("Data Preprocessing & Warehouse Audit", "Module 2 cleaning results and Module 3 table row counts")
    if audit:
        rows = [
            ("Raw click rows loaded", "raw_click_rows"), ("Clean click rows retained", "clean_click_rows"),
            ("Click duplicates removed", "click_duplicates_removed"), ("Raw purchase rows loaded", "raw_buy_rows"),
            ("Clean purchase rows retained", "clean_buy_rows"), ("Total transaction baskets", "total_baskets"),
            ("Multi-item baskets (2+)", "multi_item_baskets"),
        ]
        st.dataframe(pd.DataFrame([{"Metric": lbl, "Count": audit.get(k, 0)} for lbl, k in rows]), hide_index=True, width="stretch", alt="Data cleaning and preprocessing audit metrics")
    if wh_counts:
        st.caption(f"Backend: {summary.get('warehouse_dialect', 'sqlite').upper()} | " + ", ".join(f"{k}: {v:,}" for k, v in wh_counts.items()))

st.space("small")
with st.container(border=True):
    card_header("Interactive OLAP Operations", "Execute Roll-up, Drill-down, Slice, and Dice queries on the Star Schema", certified=True)
    op = st.segmented_control("Select OLAP Operation", ["Roll-up (Monthly / Yearly)", "Drill-down (Daily)", "Slice (By Event Type)", "Dice (Product and Month)"], default="Roll-up (Monthly / Yearly)", required=True, key="olap_operation")

    if op == "Roll-up (Monthly / Yearly)":
        gran = st.radio("Aggregation level", ["Monthly", "Yearly"], horizontal=True, key="olap_rollup_level")
        df_res = load_olap_result("rollup_monthly" if gran == "Monthly" else "rollup_yearly")
        x_col = "month_name" if gran == "Monthly" else "year"
        if gran == "Yearly":
            df_res["year"] = df_res["year"].astype(str)
        echarts_xy(df_res, x_col, [{"type": "bar", "name": "Total Revenue", "field": "total_revenue"}, {"type": "line", "name": "Orders", "field": "orders", "yAxisIndex": 1}], y_axes=[{"type": "value", "name": "Revenue"}, {"type": "value", "name": "Orders"}], legend=True, alt="OLAP roll-up chart")

    elif op == "Drill-down (Daily)":
        df_res = load_olap_result("drilldown_daily")
        sel_m = st.multiselect("Focus on month(s)", sorted(df_res["month_name"].unique()), placeholder="All months", key="olap_dd_month")
        if sel_m:
            df_res = df_res[df_res["month_name"].isin(sel_m)]
        echarts_xy(df_res[["full_date", "daily_revenue"]], "full_date", [{"type": "line", "name": "Daily Revenue", "field": "daily_revenue", "smooth": True, "showSymbol": False, "areaStyle": {"opacity": 0.2}}], zoom=True, alt="OLAP daily drill-down trend")

    elif op == "Slice (By Event Type)":
        ev = st.segmented_control("Slice event type", ["Purchase", "View"], default="Purchase", required=True, key="olap_slice_ev")
        df_res = load_olap_result("slice_event", event_type=ev)
        echarts_xy(df_res.head(12), "category_label", [{"type": "bar", "name": f"{ev} Events", "field": "event_count", "itemStyle": {"color": "#0EA5E9" if ev == "View" else "#10B981"}}], alt=f"OLAP slice showing {ev} events by category")

    else:
        c1, c2, c3 = st.columns(3)
        all_cats = sorted(dim_product["category_label"].dropna().unique())
        all_months = sorted(dim_time["month"].dropna().unique())
        dice_cats = c1.multiselect("Select Categories", all_cats, default=all_cats[:3], key="olap_dice_cats")
        dice_months = c2.multiselect("Select Months", all_months, default=all_months[:3], key="olap_dice_months")
        products = dim_product[dim_product["total_purchases"] > 0]
        if dice_cats:
            products = products[products["category_label"].isin(dice_cats)]
        items = c3.multiselect("Select item IDs", sorted(products["item_id"].tolist()), placeholder="All products", key="olap_dice_items")
        df_res = load_olap_result("dice_category_month", categories=tuple(dice_cats), months=tuple(dice_months), item_ids=tuple(items))
        if not df_res.empty:
            agg = df_res.groupby("item_id", as_index=False)["revenue"].sum().nlargest(10, "revenue")
            agg["item_id"] = agg["item_id"].astype(str)
            echarts_xy(agg, "item_id", [{"type": "bar", "name": "Revenue", "field": "revenue"}], height=260, alt="Revenue for the top matching item IDs")

    st.dataframe(df_res.head(100), hide_index=True, width="stretch", alt="OLAP query result table")
