"""Home / Executive Overview page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard.theme import (
    card_header,
    echarts_xy,
    load_clean_buys,
    load_clean_clicks,
    load_mining_outputs,
    load_warehouse_table,
    render_kpi_row,
)

clicks_df = load_clean_clicks()
buys_df = load_clean_buys()
dim_session = load_warehouse_table("dim_session")
dim_product = load_warehouse_table("dim_product")
_, rules_df, _, _ = load_mining_outputs()

with st.container(border=True):
    f1, f2, f3 = st.columns([2, 2, 1], vertical_alignment="bottom")
    selected_cats = f1.multiselect("Product category filter", sorted(dim_product["category_label"].dropna().unique()), placeholder="All categories", key="home_cat_filter")
    min_d, max_d = clicks_df["timestamp"].dt.date.min(), clicks_df["timestamp"].dt.date.max()
    date_range = f2.date_input("Activity date range", value=(min_d, max_d), min_value=min_d, max_value=max_d, key="home_date_filter")
    granularity = f3.segmented_control("Trend view", ["Daily", "Monthly"], default="Daily", required=True, key="home_granularity")

c_filt, b_filt = clicks_df, buys_df
if selected_cats:
    c_filt = c_filt[c_filt["category_label"].isin(selected_cats)]
    b_filt = b_filt[b_filt["category_label"].isin(selected_cats)]
if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
    c_filt = c_filt[c_filt["timestamp"].dt.date.between(*date_range)]
    b_filt = b_filt[b_filt["timestamp"].dt.date.between(*date_range)]

total_sessions = int(pd.concat([c_filt["session_id"], b_filt["session_id"]]).nunique())
total_clicks = len(c_filt)
buying_sessions = int(b_filt["session_id"].nunique())
total_units = int(b_filt["quantity"].sum()) if not b_filt.empty else 0
total_revenue = float(b_filt["total_amount"].sum()) if not b_filt.empty else 0.0
conv_rate = buying_sessions / max(total_sessions, 1) * 100.0
avg_order_val = total_revenue / max(buying_sessions, 1)

st.html(
    f"""
    <div class="hero-gradient-banner">
        <div style="display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:1rem;">
            <div>
                <div style="font-size:0.76rem; font-weight:700; color:#1D4ED8; text-transform:uppercase; letter-spacing:0.06em;">
                    Yoochoose Clickstream &amp; Market Basket Analytics
                </div>
                <div class="hero-title">E-Commerce Sales &amp; Co-Purchase Overview</div>
                <p class="hero-subtitle">Star-schema warehouse insights, shopping funnel diagnostics, and Apriori co-purchase intelligence.</p>
            </div>
            <div style="background:rgba(255,255,255,0.85); border:1px solid #BFDBFE; border-radius:14px; padding:0.85rem 1.2rem; min-width:210px;">
                <div style="font-size:0.73rem; font-weight:600; color:#475569; text-transform:uppercase;">Gross Transaction Value</div>
                <div style="font-family:'Fira Code',monospace; font-size:1.5rem; font-weight:700; color:#1E3A8A;">{total_revenue:,.0f}</div>
                <div style="font-size:0.78rem; color:#047857; font-weight:600;">{conv_rate:.1f}% session conversion | {len(rules_df):,} mined rules</div>
            </div>
        </div>
    </div>
    """
)

render_kpi_row([
    ("Total Sessions", f"{total_sessions:,}", f"{buying_sessions:,} with purchases", "blue"),
    ("Product Page Views", f"{total_clicks:,}", f"{total_clicks / max(total_sessions, 1):.1f} clicks / session", "indigo"),
    ("Purchased Units", f"{total_units:,}", f"{total_units / max(buying_sessions, 1):.2f} avg units / order", "mint"),
    ("Avg Order Value", f"{avg_order_val:,.0f}", f"{conv_rate:.1f}% conversion rate", "amber"),
])
st.space("small")

col_funnel, col_engage = st.columns([1.7, 1.0])
with col_funnel, st.container(border=True):
    card_header("Shopping Behavior Analysis", "Session progression from initial click to completed purchase", certified=True)
    s_clicks = c_filt.groupby("session_id")["item_id"].count()
    s_uniq = c_filt.groupby("session_id")["item_id"].nunique()
    multi_buy = int((b_filt.groupby("session_id")["item_id"].nunique() >= 2).sum()) if not b_filt.empty else 0

    funnel_df = pd.DataFrame({
        "Stage": ["All Visits", "Product Views", "Multi-Click (2+)", "High Intent (3+ Items)", "Purchases"],
        "Sessions": [total_sessions, int((s_clicks >= 1).sum()), int((s_clicks >= 2).sum()), int((s_uniq >= 3).sum()), buying_sessions],
    })
    c_chart, c_stats = st.columns([2.2, 1.0])
    with c_chart:
        echarts_xy(funnel_df, "Stage", [{"type": "bar", "barWidth": "46%", "field": "Sessions", "itemStyle": {"color": "#2563EB"}}], height=260, alt="Shopping behavior funnel from all visits to completed purchases")
    with c_stats:
        st.metric("Browse-Only Sessions", f"{max(0, total_sessions - buying_sessions):,}")
        st.metric("Single-Click Bounces", f"{int((s_clicks == 1).sum()):,}")
        st.metric("Multi-Item Baskets", f"{multi_buy:,}")

with col_engage, st.container(border=True):
    card_header("Customer Engagement Breakdown", "Session intensity tiers across active traffic")
    tiers = [("Very Engaged", "#10B981"), ("Engaged", "#3B82F6"), ("Weakly Engaged", "#6366F1"), ("Not Engaged", "#94A3B8")]
    counts = dim_session["engagement_tier"].value_counts()
    total_t = max(int(counts.sum()), 1)
    st.html("".join(
        f'<div style="margin-bottom:0.85rem;"><div style="display:flex; justify-content:space-between; font-size:0.85rem; font-weight:600; color:#1E293B;">'
        f'<span>{t}</span><span style="font-family:Fira Code,monospace;">{counts.get(t, 0) / total_t * 100:.1f}% ({counts.get(t, 0):,})</span></div>'
        f'<div class="engagement-bar-bg"><div class="engagement-bar-fill" style="width:{counts.get(t, 0) / total_t * 100:.1f}%; background:{clr};"></div></div></div>'
        for t, clr in tiers
    ))

st.space("small")

col_trend, col_donut = st.columns([1.6, 1.0])
with col_trend, st.container(border=True):
    card_header("Clickstream & Conversion Trend", "Sessions and purchasing orders over time")
    freq_code = "D" if granularity == "Daily" else "M"
    c_p = c_filt.assign(period=c_filt["timestamp"].dt.to_period(freq_code).dt.to_timestamp()).groupby("period")["session_id"].nunique()
    b_p = b_filt.assign(period=b_filt["timestamp"].dt.to_period(freq_code).dt.to_timestamp()).groupby("period")["session_id"].nunique()
    trend_df = pd.concat([c_p.rename("Active Sessions"), b_p.rename("Purchasing Sessions")], axis=1).fillna(0).reset_index()
    trend_df["period"] = trend_df["period"].dt.strftime("%Y-%m-%d" if freq_code == "D" else "%Y-%m")
    trend_df["Conversion %"] = (trend_df["Purchasing Sessions"] / trend_df["Active Sessions"].replace(0, pd.NA) * 100).fillna(0).round(2)

    echarts_xy(
        trend_df, "period",
        [
            {"type": "line", "name": "Active Sessions", "field": "Active Sessions", "smooth": True, "showSymbol": False, "areaStyle": {"opacity": 0.18}},
            {"type": "line", "name": "Conversion %", "field": "Conversion %", "yAxisIndex": 1, "smooth": True, "showSymbol": False},
        ],
        y_axes=[{"type": "value", "name": "Sessions"}, {"type": "value", "name": "Conv %", "axisLabel": {"formatter": "{value}%"}}],
        legend=True, height=290, alt="Time series comparing active browsing sessions and conversion rate",
    )

with col_donut, st.container(border=True):
    card_header("Activity by Category", "Share of clickstream events across top categories")
    cat_counts = c_filt.groupby("category_label")["item_id"].count().nlargest(6).reset_index(name="clicks")
    st.echarts_chart(
        {
            "tooltip": {"trigger": "item", "formatter": "{b}: {c} ({d}%)"},
            "legend": {"bottom": 0, "type": "scroll"},
            "series": [{"type": "pie", "radius": ["46%", "72%"], "center": ["50%", "44%"], "label": {"show": False}, "data": [{"name": str(r.category_label), "value": int(r.clicks)} for r in cat_counts.itertuples()]}],
        },
        height=290, alt="Donut chart of clickstream distribution across top categories",
    )

st.space("small")

with st.container(border=True):
    card_header("Top Products Performance", "Highest-performing products ranked by units sold and conversion rate")
    top_prod = dim_product[dim_product["category_label"].isin(selected_cats)] if selected_cats else dim_product.copy()
    top_prod = top_prod.assign(
        conversion_pct=(top_prod["total_purchases"] / top_prod["total_views"].replace(0, pd.NA) * 100).fillna(0).clip(upper=100).round(2),
        est_revenue=(top_prod["avg_price"] * top_prod["total_purchases"]).round(2),
    ).sort_values(["total_purchases", "total_views"], ascending=False).head(15)

    st.dataframe(
        top_prod[["product_name", "item_id", "category_label", "total_views", "total_purchases", "est_revenue", "conversion_pct"]],
        hide_index=True, width="stretch",
        column_config={
            "product_name": st.column_config.TextColumn("Product Name"),
            "item_id": st.column_config.TextColumn("Item ID"),
            "category_label": st.column_config.TextColumn("Department"),
            "total_views": st.column_config.NumberColumn("Views", format="%d"),
            "total_purchases": st.column_config.NumberColumn("Units Sold", format="%d"),
            "est_revenue": st.column_config.NumberColumn("Est. Revenue", format="%,.0f"),
            "conversion_pct": st.column_config.ProgressColumn("View-to-Buy %", min_value=0, max_value=100, format="%.1f%%"),
        },
        alt="Top 15 products ranked by units sold, views, revenue, and conversion rate",
    )
