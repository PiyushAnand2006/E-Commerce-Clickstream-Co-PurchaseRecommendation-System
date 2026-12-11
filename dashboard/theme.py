"""Shared light-gradient UI helpers, ECharts builders, and cached data loaders."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.data_loader import OUTPUTS_DIR, PROCESSED_DIR
from src.warehouse import get_warehouse_engine, run_olap_query


def inject_light_gradient_theme() -> None:
    """Apply soft user-friendly light-gradient surfaces and card polish."""
    st.html(
        """
        <style>
        .stApp {
            background: linear-gradient(135deg, #F4F8FF 0%, #EEF4FF 42%, #F3F0FF 78%, #ECFDF5 100%);
            background-attachment: fixed;
        }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #FFFFFF 0%, #F1F6FF 65%, #EEF2FF 100%) !important;
        }
        .hero-gradient-banner {
            background: linear-gradient(125deg, #E0ECFF 0%, #DBEAFE 38%, #E0E7FF 72%, #D1FAE5 100%);
            border: 1px solid #BFDBFE;
            border-radius: 18px;
            padding: 1.4rem 1.65rem;
            box-shadow: 0 10px 28px -12px rgba(37, 99, 235, 0.16);
            margin-bottom: 1rem;
        }
        .hero-title {
            font-family: 'Outfit', sans-serif;
            font-size: 1.6rem;
            font-weight: 700;
            color: #0F172A;
            margin: 0 0 0.2rem 0;
        }
        .hero-subtitle { color: #334155; font-size: 0.94rem; margin: 0; }
        .kpi-card {
            border-radius: 16px;
            padding: 1rem 1.15rem;
            border: 1px solid #DBEAFE;
            box-shadow: 0 6px 20px -10px rgba(30, 64, 175, 0.12);
        }
        .kpi-blue   { background: linear-gradient(145deg, #FFFFFF 0%, #EFF6FF 100%); border-color: #BFDBFE; }
        .kpi-indigo { background: linear-gradient(145deg, #FFFFFF 0%, #EEF2FF 100%); border-color: #C7D2FE; }
        .kpi-mint   { background: linear-gradient(145deg, #FFFFFF 0%, #ECFDF5 100%); border-color: #A7F3D0; }
        .kpi-amber  { background: linear-gradient(145deg, #FFFFFF 0%, #FFFBEB 100%); border-color: #FDE68A; }
        .kpi-label  { font-size: 0.76rem; font-weight: 600; color: #475569; text-transform: uppercase; letter-spacing: 0.04em; }
        .kpi-value  { font-family: 'Fira Code', monospace; font-size: 1.6rem; font-weight: 700; color: #0F172A; margin: 0.25rem 0; }
        .kpi-delta  { font-size: 0.78rem; font-weight: 600; color: #1D4ED8; }
        .rec-card {
            background: linear-gradient(155deg, #FFFFFF 0%, #F8FAFF 100%);
            border: 1px solid #DBEAFE;
            border-radius: 16px;
            padding: 1.05rem;
            box-shadow: 0 8px 20px -12px rgba(37, 99, 235, 0.14);
        }
        .rec-badge { display: inline-block; padding: 0.2rem 0.6rem; border-radius: 999px; font-size: 0.73rem; font-weight: 600; margin-bottom: 0.45rem; }
        .badge-high { background: #DCFCE7; color: #166534; border: 1px solid #BBF7D0; }
        .badge-mid  { background: #DBEAFE; color: #1E40AF; border: 1px solid #BFDBFE; }
        .badge-soft { background: #EEF2FF; color: #3730A3; border: 1px solid #C7D2FE; }
        .engagement-bar-bg { width: 100%; height: 8px; background: #E2E8F0; border-radius: 999px; overflow: hidden; margin-top: 4px; }
        .engagement-bar-fill { height: 100%; border-radius: 999px; }
        </style>
        """
    )


def render_kpi_row(items: list[tuple[str, str, str, str]]) -> None:
    """Render a 4-column row of pastel-gradient KPI cards from `(label, value, delta, tone)`."""
    for col, (label, value, delta, tone) in zip(st.columns(len(items)), items):
        with col:
            st.html(
                f'<div class="kpi-card kpi-{tone}">'
                f'<div class="kpi-label">{label}</div>'
                f'<div class="kpi-value">{value}</div>'
                f'<div class="kpi-delta">{delta}</div></div>'
            )


def card_header(title: str, caption: str | None = None, *, certified: bool = False) -> None:
    badge = " :green-badge[:material/verified: Verified]" if certified else ""
    st.markdown(f"**{title}**{badge}")
    if caption:
        st.caption(caption)


def echarts_xy(
    df: pd.DataFrame,
    x: str,
    series: list[dict[str, Any]],
    *,
    alt: str,
    height: int = 290,
    horizontal: bool = False,
    y_axes: list[dict[str, Any]] | None = None,
    zoom: bool = False,
    legend: bool = False,
) -> None:
    """Render a standard Cartesian ECharts bar/line/area chart from a DataFrame source."""
    cat_axis = {"type": "category", "axisLabel": {"interval": 0, "fontSize": 11}} if not horizontal else {"type": "category"}
    val_axes = y_axes or [{"type": "value"}]
    spec: dict[str, Any] = {
        "tooltip": {"trigger": "axis"},
        "grid": {"left": "4%", "right": "4%", "top": "14%" if legend else "8%", "bottom": "18%" if zoom else "10%", "containLabel": True},
        "dataset": {"source": df},
        "xAxis": val_axes[0] if horizontal else cat_axis,
        "yAxis": cat_axis if horizontal else (val_axes[0] if len(val_axes) == 1 else val_axes),
        "series": [
            {"encode": {"x": s["field"], "y": x} if horizontal else {"x": x, "y": s["field"]}, **{k: v for k, v in s.items() if k != "field"}}
            for s in series
        ],
    }
    if legend:
        spec["legend"] = {"top": 0}
    if zoom:
        spec["dataZoom"] = [{"type": "inside"}, {"type": "slider", "height": 18}]
    st.echarts_chart(spec, height=height, alt=alt)


@st.cache_data(ttl=900)
def load_clean_clicks() -> pd.DataFrame:
    return pd.read_csv(PROCESSED_DIR / "clean_clicks.csv", parse_dates=["timestamp"])


@st.cache_data(ttl=900)
def load_clean_buys() -> pd.DataFrame:
    return pd.read_csv(PROCESSED_DIR / "clean_buys.csv", parse_dates=["timestamp"])


@st.cache_data(ttl=900)
def load_baskets() -> pd.DataFrame:
    return pd.read_csv(PROCESSED_DIR / "transaction_baskets.csv")


@st.cache_data(ttl=900)
def load_warehouse_table(table_name: str) -> pd.DataFrame:
    engine, _ = get_warehouse_engine()
    return pd.read_sql_table(table_name, engine)


@st.cache_data(ttl=900)
def load_mining_outputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    freq = pd.read_csv(OUTPUTS_DIR / "frequent_itemsets.csv")
    rules = pd.read_csv(OUTPUTS_DIR / "association_rules.csv")
    eval_df = pd.read_csv(OUTPUTS_DIR / "evaluation_metrics.csv")
    recs_p = OUTPUTS_DIR / "recommendations.csv"
    return freq, rules, eval_df, pd.read_csv(recs_p) if recs_p.exists() else pd.DataFrame()


@st.cache_data(ttl=900)
def load_pipeline_summary() -> dict[str, Any]:
    p = OUTPUTS_DIR / "pipeline_summary.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


@st.cache_data(ttl=900)
def load_olap_result(query_name: str, categories: tuple[str, ...] = (), months: tuple[int, ...] = (), event_type: str = "Purchase", item_ids: tuple[int, ...] = ()) -> pd.DataFrame:
    return run_olap_query(query_name, categories=list(categories), months=list(months), event_type=event_type, item_ids=list(item_ids))
