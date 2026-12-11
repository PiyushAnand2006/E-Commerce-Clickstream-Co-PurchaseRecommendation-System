"""Purchase & Revenue Analytics page."""

from __future__ import annotations

import streamlit as st
from dashboard.theme import card_header, echarts_xy, load_baskets, load_clean_buys, render_kpi_row

buys_df = load_clean_buys()
baskets_df = load_baskets()

with st.container(border=True):
    f1, f2 = st.columns([2, 1], vertical_alignment="bottom")
    sel_cats = f1.multiselect("Filter by category", sorted(buys_df["category_label"].dropna().unique()), placeholder="All categories", key="purch_cats")
    min_items = f2.slider("Minimum items in basket", 1, 5, 1, key="purch_min_items")

b_view = buys_df[buys_df["category_label"].isin(sel_cats)] if sel_cats else buys_df
baskets_filt = baskets_df[baskets_df["item_count"] >= min_items]
if sel_cats:
    baskets_filt = baskets_filt[baskets_filt["session_id"].isin(set(b_view["session_id"]))]
b_view = b_view[b_view["session_id"].isin(set(baskets_filt["session_id"]))]

total_rev = float(b_view["total_amount"].sum()) if not b_view.empty else 0.0
total_orders = int(b_view["session_id"].nunique())
total_units = int(b_view["quantity"].sum()) if not b_view.empty else 0

render_kpi_row([
    ("Total Revenue", f"{total_rev:,.0f}", f"{total_orders:,} completed orders", "blue"),
    ("Total Units Sold", f"{total_units:,}", f"{baskets_filt['item_count'].mean() if not baskets_filt.empty else 0:.2f} avg distinct items", "indigo"),
    ("Avg Basket Value", f"{total_rev / max(total_orders, 1):,.0f}", "Per purchasing session", "mint"),
    ("Multi-Item Order Share", f"{(baskets_filt['item_count'].ge(2).mean() * 100 if not baskets_filt.empty else 0):.1f}%", "Co-purchase eligible orders", "amber"),
])
st.space("small")

col_daily, col_basket = st.columns([1.6, 1.0])
with col_daily, st.container(border=True):
    card_header("Daily Purchase & Revenue Trend", "Revenue and order count progression over time")
    daily = b_view.assign(date=b_view["timestamp"].dt.strftime("%Y-%m-%d")).groupby("date", as_index=False).agg(orders=("session_id", "nunique"), revenue=("total_amount", "sum")).sort_values("date")
    echarts_xy(
        daily, "date",
        [
            {"type": "line", "name": "Revenue", "field": "revenue", "smooth": True, "showSymbol": False, "areaStyle": {"opacity": 0.2}},
            {"type": "bar", "name": "Orders", "field": "orders", "yAxisIndex": 1, "itemStyle": {"opacity": 0.7}},
        ],
        y_axes=[{"type": "value", "name": "Revenue"}, {"type": "value", "name": "Orders"}],
        zoom=True, legend=True, height=310, alt="Daily revenue trend and order count",
    )

with col_basket, st.container(border=True):
    card_header("Basket Size Distribution", "Number of distinct products per transaction")
    bins = baskets_filt["item_count"].clip(upper=5).value_counts().sort_index().reset_index()
    bins.columns = ["items", "orders"]
    bins["label"] = bins["items"].map(lambda n: f"{n}+ items" if n == 5 else f"{n} item" if n == 1 else f"{n} items")
    echarts_xy(bins[["label", "orders"]], "label", [{"type": "bar", "barWidth": "48%", "field": "orders", "itemStyle": {"color": "#6366F1"}}], height=310, alt="Distribution of distinct items per purchase basket")

st.space("small")
with st.container(border=True):
    card_header("Monthly Sales & Order Cohort Comparison", "Monthly revenue and order volume breakdown")
    monthly = b_view.assign(month=b_view["timestamp"].dt.strftime("%Y-%m")).groupby("month", as_index=False).agg(units=("quantity", "sum"), revenue=("total_amount", "sum")).sort_values("month")
    echarts_xy(
        monthly, "month",
        [{"type": "bar", "name": "Revenue", "field": "revenue"}, {"type": "bar", "name": "Units Sold", "field": "units", "yAxisIndex": 1}],
        y_axes=[{"type": "value", "name": "Revenue"}, {"type": "value", "name": "Units"}],
        legend=True, height=280, alt="Monthly revenue and units sold comparison",
    )
