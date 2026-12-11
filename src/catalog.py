"""Display labels for anonymized Yoochoose items."""
import pandas as pd
from src.preprocessing import map_category_label


def build_product_catalog(item_ids, rules_df=None, raw_categories=None):
    categories = raw_categories or {}
    return {int(i): (f"Item {int(i)}", map_category_label(categories.get(int(i), "0"))) for i in item_ids}


def format_item_list(item_expr: str, catalog: dict[int, tuple[str, str]]) -> str:
    """Format anonymized item IDs without inventing product descriptions."""
    parts = [p.strip() for p in str(item_expr).split(",") if p.strip()]
    names = [catalog[int(p)][0] if p.isdigit() and int(p) in catalog else f"Item {p}" for p in parts]
    return ", ".join(names)
