"""Module 5: Co-Purchase Recommendation Engine with Category/Popularity Fallback."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import pandas as pd

from src.data_loader import OUTPUTS_DIR


def _badge_for(lift: float, confidence: float) -> str:
    if lift >= 2.0 and confidence >= 0.35:
        return "High Association"
    return "Strong Co-Purchase" if lift >= 1.25 else "Related Item"


def get_recommendations(
    item_id: int | str,
    rules_df: pd.DataFrame,
    products_df: pd.DataFrame,
    top_k: int = 5,
    min_support: float = 0.0,
    min_confidence: float = 0.0,
) -> list[dict[str, Any]]:
    """Return top `top_k` recommendations ranked by Confidence & Lift, with popularity fallback."""
    target = str(item_id).strip()
    prod_map = (
        products_df.assign(item_str=products_df["item_id"].astype(str))
        .drop_duplicates("item_str")
        .set_index("item_str")
    )
    recs: list[dict[str, Any]] = []
    seen = {target}

    if rules_df is not None and not rules_df.empty:
        filtered = rules_df[(rules_df["support"] >= min_support) & (rules_df["confidence"] >= min_confidence)]
        matches = (
            filtered[filtered["antecedents"].astype(str).str.split(r"\s*,\s*").apply(lambda lst: lst == [target])]
            .sort_values(["confidence", "lift", "support"], ascending=False)
            if not filtered.empty
            else filtered
        )

        for row in matches.itertuples():
            for cid in (c.strip() for c in str(row.consequents).split(",") if c.strip()):
                if cid in seen:
                    continue
                seen.add(cid)
                meta = prod_map.loc[cid] if cid in prod_map.index else None
                pname = str(meta["product_name"]) if meta is not None and "product_name" in meta else f"Item {cid}"
                recs.append({
                    "recommended_item_id": int(cid) if cid.isdigit() else cid,
                    "recommended_product_name": pname,
                    "category_label": str(meta["category_label"]) if meta is not None else "General Catalog",
                    "avg_price": float(meta["avg_price"]) if meta is not None else 0.0,
                    "total_purchases": int(meta["total_purchases"]) if meta is not None else 0,
                    "confidence": round(float(row.confidence), 4),
                    "lift": round(float(row.lift), 4),
                    "support": round(float(row.support), 4),
                    "match_type": "Association Rule",
                    "badge": _badge_for(float(row.lift), float(row.confidence)),
                })
                if len(recs) >= top_k:
                    return recs

    if products_df is not None and not products_df.empty and len(recs) < top_k:
        target_cat = str(prod_map.loc[target, "category_label"]) if target in prod_map.index else None
        pool = products_df[~products_df["item_id"].astype(str).isin(seen)].copy()
        pool["same_cat"] = pool["category_label"].eq(target_cat) if target_cat else False
        pool = pool.sort_values(["same_cat", "total_purchases", "total_views"], ascending=False)

        for row in pool.head(top_k - len(recs)).itertuples():
            cid = str(row.item_id)
            recs.append({
                "recommended_item_id": int(cid) if cid.isdigit() else cid,
                "recommended_product_name": str(getattr(row, "product_name", f"Item {cid}")),
                "category_label": str(row.category_label),
                "avg_price": float(getattr(row, "avg_price", 0.0)),
                "total_purchases": int(getattr(row, "total_purchases", 0)),
                "confidence": 0.0,
                "lift": 1.0,
                "support": 0.0,
                "match_type": "Category Popularity Fallback" if row.same_cat else "Top Popularity Fallback",
                "badge": "Popular in Category" if row.same_cat else "Trending Item",
            })

    return recs


def export_top_recommendations(
    rules_df: pd.DataFrame,
    products_df: pd.DataFrame,
    output_dir: Path | str | None = None,
    max_products: int = 100,
    top_k: int = 5,
) -> pd.DataFrame:
    out_dir = Path(output_dir) if output_dir else OUTPUTS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    ant_items = [
        item.strip()
        for ant in (rules_df["antecedents"].astype(str) if rules_df is not None and not rules_df.empty else [])
        for item in ant.split(",") if item.strip()
    ]
    cat_items = (
        products_df.sort_values("total_purchases", ascending=False)["item_id"].astype(str).tolist()
        if products_df is not None and not products_df.empty else []
    )
    seed_ids = list(dict.fromkeys(ant_items + cat_items))[:max_products]

    rows = [
        {"selected_item_id": int(pid) if pid.isdigit() else pid, "rank": rank, **rec}
        for pid in seed_ids
        for rank, rec in enumerate(get_recommendations(pid, rules_df, products_df, top_k=top_k), start=1)
    ]
    rec_df = pd.DataFrame(rows)
    rec_df.to_csv(out_dir / "recommendations.csv", index=False)
    return rec_df
