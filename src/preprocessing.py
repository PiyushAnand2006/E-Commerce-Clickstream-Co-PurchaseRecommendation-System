"""Module 2: Data Cleaning, Timestamp Parsing & Basket Generation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import pandas as pd

from src.data_loader import PROCESSED_DIR


def map_category_label(raw_cat: Any) -> str:
    val = "" if pd.isna(raw_cat) else str(raw_cat).strip()
    if val in ("", "0", "nan", "None"):
        return "General Catalog"
    if val.upper() == "S":
        return "Promotional Offer"
    if val.isdigit():
        return f"Category {int(val)}" if 1 <= int(val) <= 12 else "Brand Collection"
    return f"Category {val}"


def _clean_base(df: pd.DataFrame, prefix: str) -> tuple[pd.DataFrame, dict[str, int]]:
    raw_rows = len(df)
    clean = df.dropna(subset=["session_id", "item_id", "timestamp"]).copy()
    missing_removed = raw_rows - len(clean)

    clean["session_id"] = clean["session_id"].astype("int64")
    clean["item_id"] = clean["item_id"].astype("int64")
    clean["timestamp"] = pd.to_datetime(clean["timestamp"], errors="coerce", utc=True).dt.tz_localize(None)

    before_ts = len(clean)
    clean = clean.dropna(subset=["timestamp"])
    return clean, {
        f"raw_{prefix}_rows": raw_rows,
        f"{prefix}_missing_removed": missing_removed,
        f"{prefix}_invalid_ts_removed": before_ts - len(clean),
    }


def clean_clicks(clicks_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    df, stats = _clean_base(clicks_df, "click")
    df["category"] = df["category"].fillna("0").astype(str).str.strip()
    df["category_label"] = df["category"].map(map_category_label)
    df["event_type"] = "View"

    before = len(df)
    df = df.drop_duplicates(subset=["session_id", "timestamp", "item_id", "category"])
    stats["click_duplicates_removed"] = before - len(df)
    stats["clean_click_rows"] = len(df)
    return df.sort_values(["session_id", "timestamp"]).reset_index(drop=True), stats


def clean_buys(buys_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    df, stats = _clean_base(buys_df, "buy")
    df["price"] = pd.to_numeric(df["price"], errors="coerce").fillna(0.0)
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce").fillna(1).astype("int64")

    before_valid = len(df)
    df = df[(df["price"] >= 0) & (df["quantity"] > 0)].copy()
    stats["buy_invalid_values_removed"] = before_valid - len(df)

    df["event_type"] = "Purchase"
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["session_id", "timestamp", "item_id", "price", "quantity"])
    stats["buy_duplicates_removed"] = before_dedup - len(df)
    stats["clean_buy_rows"] = len(df)

    df["total_amount"] = (df["price"] * df["quantity"]).round(2)
    return df.sort_values(["session_id", "timestamp"]).reset_index(drop=True), stats


def build_transaction_baskets(buys_clean: pd.DataFrame) -> pd.DataFrame:
    if buys_clean.empty:
        return pd.DataFrame(columns=["session_id", "items", "item_count", "total_units", "basket_value", "purchase_date"])
    return (
        buys_clean.groupby("session_id")
        .agg(
            items=("item_id", lambda x: ",".join(str(i) for i in dict.fromkeys(x))),
            item_count=("item_id", "nunique"),
            total_units=("quantity", "sum"),
            basket_value=("total_amount", "sum"),
            purchase_date=("timestamp", "min"),
        )
        .reset_index()
    )


def run_preprocessing(
    clicks_df: pd.DataFrame,
    buys_df: pd.DataFrame,
    output_dir: Path | str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    out_dir = Path(output_dir) if output_dir else PROCESSED_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    clicks_clean, click_stats = clean_clicks(clicks_df)
    buys_clean, buy_stats = clean_buys(buys_df)

    cat_map = clicks_clean.groupby("item_id")["category_label"].agg(lambda s: s.mode().iloc[0]).to_dict()
    buys_clean["category_label"] = buys_clean["item_id"].map(cat_map).fillna("General Catalog")
    baskets = build_transaction_baskets(buys_clean)

    clicks_clean.to_csv(out_dir / "clean_clicks.csv", index=False)
    buys_clean.to_csv(out_dir / "clean_buys.csv", index=False)
    baskets.to_csv(out_dir / "transaction_baskets.csv", index=False)

    audit = {
        **click_stats,
        **buy_stats,
        "total_baskets": len(baskets),
        "multi_item_baskets": int((baskets["item_count"] >= 2).sum()) if not baskets.empty else 0,
        "unique_sessions": int(pd.concat([clicks_clean["session_id"], buys_clean["session_id"]]).nunique()),
        "unique_products": int(pd.concat([clicks_clean["item_id"], buys_clean["item_id"]]).nunique()),
    }
    (out_dir / "preprocessing_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    return clicks_clean, buys_clean, baskets, audit
