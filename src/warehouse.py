"""Module 3: Star Schema Data Warehouse & OLAP Query Engine."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from src.catalog import build_product_catalog
from src.data_loader import BASE_DIR

DEFAULT_SQLITE_PATH = BASE_DIR / "data" / "ecommerce_dw.db"

OLAP_SQL = {
    "rollup_monthly": """
        SELECT t.year, t.month, t.month_name,
               COUNT(DISTINCT ft.session_id) AS orders,
               SUM(ft.quantity) AS units_sold,
               ROUND(SUM(ft.total_amount), 2) AS total_revenue
        FROM fact_transaction ft JOIN dim_time t ON ft.time_key = t.time_key
        GROUP BY t.year, t.month, t.month_name ORDER BY t.year, t.month
    """,
    "rollup_yearly": """
        SELECT t.year,
               COUNT(DISTINCT ft.session_id) AS orders,
               SUM(ft.quantity) AS units_sold,
               ROUND(SUM(ft.total_amount), 2) AS total_revenue
        FROM fact_transaction ft JOIN dim_time t ON ft.time_key = t.time_key
        GROUP BY t.year ORDER BY t.year
    """,
    "drilldown_daily": """
        SELECT t.full_date, t.year, t.month, t.month_name, t.day_of_week,
               COUNT(DISTINCT ft.session_id) AS orders,
               SUM(ft.quantity) AS units_sold,
               ROUND(SUM(ft.total_amount), 2) AS daily_revenue
        FROM fact_transaction ft JOIN dim_time t ON ft.time_key = t.time_key
        GROUP BY t.full_date, t.year, t.month, t.month_name, t.day_of_week
        ORDER BY t.full_date
    """,
    "slice_event": """
        SELECT p.category_label, e.event_type,
               COUNT(*) AS event_count,
               COUNT(DISTINCT fc.session_id) AS unique_sessions
        FROM fact_clickstream fc
        JOIN dim_event e ON fc.event_key = e.event_key
        JOIN dim_product p ON fc.product_key = p.product_key
        WHERE e.event_type = :event_type
        GROUP BY p.category_label, e.event_type ORDER BY event_count DESC
    """,
    "slice_purchase": """
        SELECT p.category_label, 'Purchase' AS event_type,
               COUNT(*) AS event_count,
               COUNT(DISTINCT ft.session_id) AS unique_sessions
        FROM fact_transaction ft
        JOIN dim_product p ON ft.product_key = p.product_key
        GROUP BY p.category_label ORDER BY event_count DESC
    """,
}


def get_warehouse_engine(
    mysql_url: str | None = None,
    sqlite_path: Path | str | None = None,
) -> tuple[Engine, str]:
    """Connect to MySQL if `ECOMMERCE_MYSQL_URL` is set & reachable; otherwise use SQLite."""
    url = mysql_url or os.environ.get("ECOMMERCE_MYSQL_URL")
    if url:
        engine = create_engine(url, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return engine, "mysql"

    db_path = Path(sqlite_path) if sqlite_path else DEFAULT_SQLITE_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return create_engine(f"sqlite:///{db_path.as_posix()}"), "sqlite"


def classify_engagement(total_clicks: int, has_purchase: int) -> str:
    if has_purchase and total_clicks >= 4:
        return "Very Engaged"
    if has_purchase or total_clicks >= 4:
        return "Engaged"
    return "Weakly Engaged" if total_clicks >= 2 else "Not Engaged"


def build_star_schema_frames(
    clicks_clean: pd.DataFrame,
    buys_clean: pd.DataFrame,
    rules_df: pd.DataFrame | None = None,
) -> dict[str, pd.DataFrame]:
    """Build Star Schema dimension and fact DataFrames."""
    dim_event = pd.DataFrame([
        {"event_key": 1, "event_type": "View", "event_description": "Product click or page view"},
        {"event_key": 2, "event_type": "Purchase", "event_description": "Completed product purchase"},
    ])

    c_sess = clicks_clean.groupby("session_id").agg(first_c=("timestamp", "min"), last_c=("timestamp", "max"), total_clicks=("item_id", "count"))
    b_sess = buys_clean.groupby("session_id").agg(first_b=("timestamp", "min"), last_b=("timestamp", "max"), total_buys=("item_id", "count"))
    dim_session = c_sess.join(b_sess, how="outer").reset_index()
    dim_session["first_seen"] = dim_session[["first_c", "first_b"]].min(axis=1)
    dim_session["last_seen"] = dim_session[["last_c", "last_b"]].max(axis=1)
    dim_session["total_clicks"] = dim_session["total_clicks"].fillna(0).astype("int64")
    dim_session["total_buys"] = dim_session["total_buys"].fillna(0).astype("int64")
    dim_session["has_purchase"] = (dim_session["total_buys"] > 0).astype("int64")
    dim_session["duration_seconds"] = (
        (pd.to_datetime(dim_session["last_seen"]) - pd.to_datetime(dim_session["first_seen"]))
        .dt.total_seconds().fillna(0).clip(lower=0).astype("int64")
    )
    dim_session["engagement_tier"] = [
        classify_engagement(c, p) for c, p in zip(dim_session["total_clicks"], dim_session["has_purchase"])
    ]
    dim_session = dim_session[
        ["session_id", "first_seen", "last_seen", "duration_seconds", "total_clicks", "total_buys", "has_purchase", "engagement_tier"]
    ].sort_values("session_id").reset_index(drop=True)
    dim_session.insert(0, "session_key", range(1, len(dim_session) + 1))

    c_prod = clicks_clean.groupby("item_id").agg(
        category=("category", lambda s: s.mode().iloc[0]),
        category_label=("category_label", lambda s: s.mode().iloc[0]),
        total_views=("session_id", "count"),
    )
    b_prod = buys_clean.groupby("item_id").agg(avg_price=("price", "mean"), total_purchases=("quantity", "sum"))
    dim_product = c_prod.join(b_prod, how="outer").reset_index()
    dim_product["category"] = dim_product["category"].fillna("0")
    dim_product["category_label"] = dim_product["category_label"].fillna("General Catalog")
    dim_product["avg_price"] = dim_product["avg_price"].fillna(0.0).round(2)
    dim_product["total_views"] = dim_product["total_views"].fillna(0).astype("int64")
    dim_product["total_purchases"] = dim_product["total_purchases"].fillna(0).astype("int64")

    raw_cats = dict(zip(dim_product["item_id"], dim_product["category"]))
    catalog = build_product_catalog(dim_product["item_id"], rules_df=rules_df, raw_categories=raw_cats)
    dim_product["product_name"] = dim_product["item_id"].map(lambda i: catalog[int(i)][0])
    dim_product["category_label"] = dim_product["item_id"].map(lambda i: catalog[int(i)][1])

    dim_product = dim_product.sort_values("item_id").reset_index(drop=True)
    dim_product.insert(0, "product_key", range(1, len(dim_product) + 1))

    dates = pd.concat([clicks_clean["timestamp"], buys_clean["timestamp"]]).dt.normalize().dropna().drop_duplicates().sort_values()
    dim_time = pd.DataFrame({
        "time_key": range(1, len(dates) + 1),
        "full_date": dates.dt.strftime("%Y-%m-%d").values,
        "year": dates.dt.year.values,
        "quarter": dates.dt.quarter.values,
        "month": dates.dt.month.values,
        "month_name": dates.dt.strftime("%b").values,
        "day": dates.dt.day.values,
        "day_of_week": dates.dt.day_name().values,
        "is_weekend": dates.dt.day_of_week.isin([5, 6]).astype("int64").values,
    })

    s_map = dict(zip(dim_session["session_id"], dim_session["session_key"]))
    p_map = dict(zip(dim_product["item_id"], dim_product["product_key"]))
    t_map = dict(zip(dim_time["full_date"], dim_time["time_key"]))

    fc = clicks_clean[["session_id", "item_id", "timestamp"]].assign(event_key=1, transaction_id=None)
    fc["event_ts"] = pd.to_datetime(fc["timestamp"])
    fc["session_key"] = fc["session_id"].map(s_map)
    fc["product_key"] = fc["item_id"].map(p_map)
    fc["time_key"] = fc["event_ts"].dt.strftime("%Y-%m-%d").map(t_map)
    fc["event_hour"] = fc["event_ts"].dt.hour.astype("int64")
    fc["event_count"] = 1
    fact_clickstream = fc[["session_key", "product_key", "time_key", "event_key", "session_id", "transaction_id", "event_ts", "event_hour", "event_count"]]
    fact_clickstream.insert(0, "click_id", range(1, len(fact_clickstream) + 1))

    ft = buys_clean.copy()
    ft["event_ts"] = pd.to_datetime(ft["timestamp"])
    ft["session_key"] = ft["session_id"].map(s_map)
    ft["product_key"] = ft["item_id"].map(p_map)
    ft["time_key"] = ft["event_ts"].dt.strftime("%Y-%m-%d").map(t_map)
    fact_transaction = ft[["session_key", "product_key", "time_key", "session_id", "event_ts", "price", "quantity", "total_amount"]].reset_index(drop=True)
    fact_transaction.insert(0, "transaction_line_id", range(1, len(fact_transaction) + 1))

    return {
        "dim_event": dim_event,
        "dim_session": dim_session,
        "dim_product": dim_product,
        "dim_time": dim_time,
        "fact_clickstream": fact_clickstream,
        "fact_transaction": fact_transaction,
    }


def load_warehouse(
    clicks_clean: pd.DataFrame,
    buys_clean: pd.DataFrame,
    rules_df: pd.DataFrame | None = None,
    mysql_url: str | None = None,
    sqlite_path: Path | str | None = None,
    raw_clicks=None,
    raw_buys=None,
) -> tuple[str, dict[str, int]]:
    engine, dialect = get_warehouse_engine(mysql_url, sqlite_path)
    frames = build_star_schema_frames(clicks_clean, buys_clean, rules_df=rules_df)
    counts: dict[str, int] = {}

    for name, raw in [("raw_clicks", raw_clicks), ("raw_buys", raw_buys)]:
        if raw is not None:
            frames[name] = raw.rename(columns={"timestamp": "event_ts"}).copy()
            frames[name]["event_ts"] = pd.to_datetime(frames[name]["event_ts"], utc=True).dt.tz_localize(None)

    if rules_df is not None:
        rule_columns = ["antecedents", "consequents", "antecedent support", "consequent support", "support", "confidence", "lift", "leverage", "conviction"]
        frames["association_rules"] = rules_df.reindex(columns=rule_columns).rename(columns=lambda c: c.replace(" ", "_"))
        frames["association_rules"] = frames["association_rules"].replace([float("inf"), -float("inf")], None)

    if dialect == "mysql":
        ddl = (BASE_DIR / "database" / "create_tables.sql").read_text()
        ddl = "\n".join(line for line in ddl.splitlines() if not line.strip().startswith(("--", "USE ")))
        with engine.begin() as conn:
            for statement in ddl.split(";"):
                if statement.strip():
                    conn.execute(text(statement))
        with engine.begin() as conn:
            for name in reversed(frames):
                conn.execute(text(f"DELETE FROM {name}"))
            for name, df in frames.items():
                df.to_sql(name, conn, if_exists="append", index=False, chunksize=1000)
                counts[name] = len(df)
    else:
        with engine.begin() as conn:
            for name, df in frames.items():
                df.to_sql(name, conn, if_exists="replace", index=False, chunksize=10000)
                counts[name] = len(df)
    return dialect, counts


def run_olap_query(
    query_name: str,
    categories: list[str] | None = None,
    months: list[int] | None = None,
    event_type: str = "Purchase",
    engine: Engine | None = None,
    item_ids: list[int] | None = None,
) -> pd.DataFrame:
    if engine is None:
        engine, _ = get_warehouse_engine()

    if query_name == "slice_event" and event_type == "Purchase":
        query_name = "slice_purchase"
    if query_name in OLAP_SQL:
        params = {"event_type": event_type} if query_name == "slice_event" else None
        return pd.read_sql_query(text(OLAP_SQL[query_name]), engine, params=params)

    if query_name == "dice_category_month":
        sql = [
            "SELECT t.month, t.month_name, p.category_label, p.item_id,",
            "       SUM(ft.quantity) AS units_sold, ROUND(SUM(ft.total_amount), 2) AS revenue",
            "FROM fact_transaction ft",
            "JOIN dim_time t ON ft.time_key = t.time_key",
            "JOIN dim_product p ON ft.product_key = p.product_key",
            "WHERE 1=1",
        ]
        params: dict[str, Any] = {}
        if categories:
            keys = [f":c{i}" for i in range(len(categories))]
            sql.append(f"AND p.category_label IN ({', '.join(keys)})")
            params.update({f"c{i}": c for i, c in enumerate(categories)})
        if months:
            keys = [f":m{i}" for i in range(len(months))]
            sql.append(f"AND t.month IN ({', '.join(keys)})")
            params.update({f"m{i}": int(m) for i, m in enumerate(months)})
        if item_ids:
            keys = [f":i{i}" for i in range(len(item_ids))]
            sql.append(f"AND p.item_id IN ({', '.join(keys)})")
            params.update({f"i{i}": int(item_id) for i, item_id in enumerate(item_ids)})
        sql.append("GROUP BY t.month, t.month_name, p.category_label, p.item_id ORDER BY revenue DESC LIMIT 50")
        return pd.read_sql_query(text("\n".join(sql)), engine, params=params)

    raise ValueError(f"Unknown OLAP query_name: {query_name}")
