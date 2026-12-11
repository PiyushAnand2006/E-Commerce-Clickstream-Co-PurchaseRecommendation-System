"""End-to-End ETL, Data Warehouse, Mining, and Recommendation Pipeline."""

from __future__ import annotations

import json
import pandas as pd

from src.association_mining import run_association_mining
from src.catalog import build_product_catalog, format_item_list
from src.data_loader import OUTPUTS_DIR, PROCESSED_DIR, load_sample_datasets, summarize_raw_data
from src.preprocessing import run_preprocessing
from src.recommendation import export_top_recommendations
from src.warehouse import build_star_schema_frames, load_warehouse


def _apply_catalog_and_persist(
    clicks_clean: pd.DataFrame,
    buys_clean: pd.DataFrame,
    freq_df: pd.DataFrame,
    rules_df: pd.DataFrame,
    eval_df: pd.DataFrame,
    raw_summary: dict,
    audit: dict,
    raw_clicks=None,
    raw_buys=None,
) -> dict:
    frames = build_star_schema_frames(clicks_clean, buys_clean, rules_df=rules_df)
    dim_product = frames["dim_product"]
    catalog = dict(zip(dim_product["item_id"], zip(dim_product["product_name"], dim_product["category_label"])))

    # Update processed clicks/buys with coherent product_name & category_label
    for df, fname in [(clicks_clean, "clean_clicks.csv"), (buys_clean, "clean_buys.csv")]:
        df["product_name"] = df["item_id"].map(lambda i: catalog.get(int(i), (f"Item {i}", "General Catalog"))[0])
        df["category_label"] = df["item_id"].map(lambda i: catalog.get(int(i), (f"Item {i}", "General Catalog"))[1])
        df.to_csv(PROCESSED_DIR / fname, index=False)

    if not freq_df.empty:
        freq_df["itemset_names"] = freq_df["itemset_str"].map(lambda s: format_item_list(s, catalog))
        freq_df.to_csv(OUTPUTS_DIR / "frequent_itemsets.csv", index=False)
    if not rules_df.empty:
        rules_df["antecedent_names"] = rules_df["antecedents"].map(lambda s: format_item_list(s, catalog))
        rules_df["consequent_names"] = rules_df["consequents"].map(lambda s: format_item_list(s, catalog))
        rules_df.to_csv(OUTPUTS_DIR / "association_rules.csv", index=False)

    dialect, wh_counts = load_warehouse(clicks_clean, buys_clean, rules_df=rules_df, raw_clicks=raw_clicks, raw_buys=raw_buys)
    rec_df = export_top_recommendations(rules_df, dim_product)

    summary = {
        "raw_summary": raw_summary,
        "preprocessing_audit": audit,
        "warehouse_dialect": dialect,
        "warehouse_counts": wh_counts,
        "frequent_itemsets_count": int(len(freq_df)),
        "association_rules_count": int(len(rules_df)),
        "evaluation": eval_df.to_dict(orient="records"),
        "recommendations_exported": int(len(rec_df)),
    }
    (OUTPUTS_DIR / "pipeline_summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    return summary


def run_full_pipeline(
    max_total_sessions: int = 75_000,
    min_buy_sessions: int = 25_000,
    min_support: float = 0.002,
    min_confidence: float = 0.15,
    from_processed: bool = False,
) -> dict:
    """Execute Modules 1 to 5 and persist processed files, warehouse DB, and outputs."""
    clicks_raw = buys_raw = None
    if from_processed and (PROCESSED_DIR / "clean_clicks.csv").exists():
        clicks_clean = pd.read_csv(PROCESSED_DIR / "clean_clicks.csv", parse_dates=["timestamp"])
        buys_clean = pd.read_csv(PROCESSED_DIR / "clean_buys.csv", parse_dates=["timestamp"])
        baskets = pd.read_csv(PROCESSED_DIR / "transaction_baskets.csv")
        audit = json.loads((PROCESSED_DIR / "preprocessing_audit.json").read_text(encoding="utf-8"))
        prev = json.loads((OUTPUTS_DIR / "pipeline_summary.json").read_text(encoding="utf-8")) if (OUTPUTS_DIR / "pipeline_summary.json").exists() else {}
        raw_summary = prev.get("raw_summary", summarize_raw_data(clicks_clean, buys_clean))
    else:
        clicks_raw, buys_raw = load_sample_datasets(max_total_sessions=max_total_sessions, min_buy_sessions=min_buy_sessions)
        raw_summary = summarize_raw_data(clicks_raw, buys_raw)
        clicks_clean, buys_clean, baskets, audit = run_preprocessing(clicks_raw, buys_raw)

    freq_df, rules_df, eval_df = run_association_mining(baskets, min_support=min_support, min_confidence=min_confidence)
    return _apply_catalog_and_persist(clicks_clean, buys_clean, freq_df, rules_df, eval_df, raw_summary, audit, clicks_raw, buys_raw)


if __name__ == "__main__":
    run_full_pipeline()
