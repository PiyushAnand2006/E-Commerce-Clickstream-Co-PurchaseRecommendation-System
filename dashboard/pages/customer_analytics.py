"""Customer & Session Analytics page."""

from __future__ import annotations

import streamlit as st
from dashboard.theme import card_header, echarts_xy, load_clean_clicks, load_warehouse_table, render_kpi_row

clicks_df = load_clean_clicks()
dim_session = load_warehouse_table("dim_session")

with st.container(border=True):
    c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
    sel_tiers = c1.pills("Filter by engagement tier", ["Very Engaged", "Engaged", "Weakly Engaged", "Not Engaged"], selection_mode="multi", key="cust_tier_filter")
    outcome = c2.segmented_control("Session outcome", ["All", "Converted", "Browse Only"], default="All", required=True, key="cust_outcome_filter")

sess_view = dim_session[dim_session["engagement_tier"].isin(sel_tiers)] if sel_tiers else dim_session
if outcome == "Converted":
    sess_view = sess_view[sess_view["has_purchase"] == 1]
elif outcome == "Browse Only":
    sess_view = sess_view[sess_view["has_purchase"] == 0]

total_s = len(sess_view)
render_kpi_row([
    ("Filtered Sessions", f"{total_s:,}", "Session-based tracking", "blue"),
    ("Avg Clicks / Session", f"{sess_view['total_clicks'].mean() if total_s else 0:.2f}", "Browsing depth indicator", "indigo"),
    ("Avg Session Duration", f"{(sess_view['duration_seconds'].mean() / 60 if total_s else 0):.1f} min", "Active browsing span", "mint"),
    ("Deep Browse Rate", f"{(sess_view['total_clicks'].ge(3).mean() * 100 if total_s else 0):.1f}%", "3+ clicks per session", "amber"),
])
st.space("small")

col1, col2 = st.columns(2)
with col1, st.container(border=True):
    card_header("Clickstream Activity by Hour of Day", "Peak browsing hours across sampled sessions")
    c_sub = clicks_df[clicks_df["session_id"].isin(set(sess_view["session_id"]))] if sel_tiers or outcome != "All" else clicks_df
    hourly = c_sub.assign(hour=c_sub["timestamp"].dt.hour).groupby("hour")["item_id"].count().reindex(range(24), fill_value=0).reset_index(name="clicks")
    hourly["hour_label"] = hourly["hour"].map(lambda h: f"{h:02d}:00")
    echarts_xy(hourly[["hour_label", "clicks"]], "hour_label", [{"type": "bar", "name": "Clicks", "field": "clicks", "itemStyle": {"color": "#3B82F6"}}], alt="Hourly clickstream volume across 24 hours")

with col2, st.container(border=True):
    card_header("Engagement Tier vs. Conversion", "How browsing engagement translates into purchases")
    tier_stats = dim_session.groupby("engagement_tier").agg(sessions=("session_id", "count"), purchasing=("has_purchase", "sum")).reindex(
        ["Very Engaged", "Engaged", "Weakly Engaged", "Not Engaged"], fill_value=0
    ).reset_index()
    echarts_xy(
        tier_stats, "engagement_tier",
        [{"type": "bar", "name": "Total Sessions", "field": "sessions"}, {"type": "bar", "name": "Purchasing Sessions", "field": "purchasing"}],
        legend=True, alt="Total vs purchasing sessions across engagement tiers",
    )

st.space("small")
with st.container(border=True):
    card_header("Session Activity Log", "Top active sessions with click counts, purchase counts, and engagement tier")
    st.dataframe(
        sess_view.sort_values(["total_buys", "total_clicks"], ascending=False).head(100)[
            ["session_id", "first_seen", "duration_seconds", "total_clicks", "total_buys", "engagement_tier"]
        ],
        hide_index=True, width="stretch", alt="Top 100 active customer sessions",
    )
