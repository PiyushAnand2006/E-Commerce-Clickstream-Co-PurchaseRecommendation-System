"""Automated test suite covering TC01 to TC11 from Section 10 of the project plan."""

from __future__ import annotations

import pandas as pd
import pytest

from src.association_mining import build_boolean_matrix, evaluate_recommendations, extract_baskets_list, mine_association_rules
from src.data_loader import OUTPUTS_DIR, PROCESSED_DIR, RAW_DIR, load_raw_buys
from src.preprocessing import build_transaction_baskets, clean_buys, clean_clicks
from src.recommendation import get_recommendations
from src.warehouse import build_star_schema_frames, get_warehouse_engine, run_olap_query


def test_tc01_tc02_datasets_exist_and_load():
    """TC01 & TC02: Verify raw and processed clickstream and purchase datasets load."""
    assert (RAW_DIR / "yoochoose-buys.dat").exists()
    assert (RAW_DIR / "yoochoose-clicks.dat").exists()
    buys_head = load_raw_buys(nrows=50)
    assert len(buys_head) == 50
    assert list(buys_head.columns) == ["session_id", "timestamp", "item_id", "price", "quantity"]


def test_tc03_tc04_cleaning_and_timestamps():
    """TC03 & TC04: Accidental duplicates removed, timestamps converted, invalid records dropped."""
    raw_clicks = pd.DataFrame(
        {
            "session_id": [101, 101, None, 102],
            "timestamp": ["2014-04-06T10:00:00.000Z", "2014-04-06T10:00:00.000Z", "2014-04-06T10:01:00.000Z", "2014-04-06T10:05:00.000Z"],
            "item_id": [501, 501, 502, 503],
            "category": ["1", "1", "2", "S"],
        }
    )
    cleaned, stats = clean_clicks(raw_clicks)
    assert stats["click_missing_removed"] == 1
    assert stats["click_duplicates_removed"] == 1
    assert len(cleaned) == 2
    assert pd.api.types.is_datetime64_any_dtype(cleaned["timestamp"])

    raw_buys = pd.DataFrame(
        {
            "session_id": [101, 101, 102],
            "timestamp": ["2014-04-06T10:10:00.000Z", "2014-04-06T10:10:00.000Z", "2014-04-06T10:15:00.000Z"],
            "item_id": [501, 501, 503],
            "price": [100.0, 100.0, -5.0],
            "quantity": [1, 1, 1],
        }
    )
    b_clean, b_stats = clean_buys(raw_buys)
    assert b_stats["buy_invalid_values_removed"] == 1
    assert b_stats["buy_duplicates_removed"] == 1
    assert len(b_clean) == 1


def test_tc05_tc06_warehouse_and_olap():
    """TC05 & TC06: Star schema builds cleanly and OLAP Roll-up/Drill-down/Slice/Dice execute."""
    if not (PROCESSED_DIR / "clean_clicks.csv").exists():
        pytest.skip("Processed CSVs not generated yet")

    engine, _ = get_warehouse_engine()
    rollup = run_olap_query("rollup_monthly", engine=engine)
    drill = run_olap_query("drilldown_daily", engine=engine)
    sliced = run_olap_query("slice_event", event_type="Purchase", engine=engine)
    diced = run_olap_query("dice_category_month", engine=engine)

    assert not rollup.empty
    assert not drill.empty
    assert not sliced.empty
    assert not diced.empty


def test_tc07_tc08_apriori_and_rules():
    """TC07 & TC08: Boolean matrix, Apriori frequent itemsets, and association rules compute."""
    baskets = [
        ["Mobile", "Earphones"],
        ["Mobile", "Earphones"],
        ["Mobile", "Earphones", "Cover"],
        ["Laptop", "Mouse"],
        ["Laptop", "Mouse"],
        ["Laptop", "Backpack"],
    ]
    mat = build_boolean_matrix(baskets)
    assert mat.shape == (6, 6)
    freq, rules = mine_association_rules(baskets, min_support=0.3, min_confidence=0.5, min_lift=1.0)
    assert not freq.empty
    assert not rules.empty
    assert {"support", "confidence", "lift"}.issubset(rules.columns)


def test_tc09_tc10_recommendations_and_fallback():
    """TC09 & TC10: Product selection returns ranked rules; unknown product triggers fallback."""
    rules = pd.DataFrame(
        [
            {"antecedents": "1001", "consequents": "1002", "support": 0.05, "confidence": 0.75, "lift": 2.4},
            {"antecedents": "1001", "consequents": "1003", "support": 0.04, "confidence": 0.55, "lift": 1.6},
        ]
    )
    products = pd.DataFrame(
        [
            {"item_id": 1001, "category_label": "Category 1", "avg_price": 500.0, "total_views": 100, "total_purchases": 20},
            {"item_id": 1002, "category_label": "Category 1", "avg_price": 200.0, "total_views": 80, "total_purchases": 15},
            {"item_id": 1003, "category_label": "Category 1", "avg_price": 150.0, "total_views": 60, "total_purchases": 10},
            {"item_id": 9999, "category_label": "Category 2", "avg_price": 300.0, "total_views": 40, "total_purchases": 5},
        ]
    )
    recs_known = get_recommendations(1001, rules, products, top_k=3)
    assert len(recs_known) == 3
    assert recs_known[0]["recommended_item_id"] == 1002
    assert recs_known[0]["match_type"] == "Association Rule"

    recs_unknown = get_recommendations(9999, rules, products, top_k=3)
    assert len(recs_unknown) == 3
    assert all(r["recommended_item_id"] != 9999 for r in recs_unknown)
    assert "Fallback" in recs_unknown[0]["match_type"]

    recs_strict = get_recommendations(1001, rules, products, top_k=3, min_confidence=0.9)
    assert all("Fallback" in r["match_type"] for r in recs_strict)


def test_tc11_processed_outputs_present():
    """Verify full pipeline outputs exist on disk."""
    if not (OUTPUTS_DIR / "association_rules.csv").exists():
        pytest.skip("Pipeline outputs not generated yet")
    for fname in ["frequent_itemsets.csv", "association_rules.csv", "recommendations.csv", "evaluation_metrics.csv"]:
        assert (OUTPUTS_DIR / fname).exists()


def test_catalog_preserves_identity():
    from src.catalog import build_product_catalog
    assert build_product_catalog([123], raw_categories={123: "42"}) == {123: ("Item 123", "Category 42")}


def test_evaluation_without_rules_has_no_popularity_fill(monkeypatch):
    import src.association_mining as mining
    monkeypatch.setattr(mining, "mine_association_rules", lambda *a, **kw: (pd.DataFrame(), pd.DataFrame()))
    baskets = pd.DataFrame({"items": ["1,2"] * 30, "item_count": [2] * 30})
    result = mining.evaluate_recommendations(baskets).set_index("model")
    assert result.loc["Apriori Association Rules", "recall_at_k"] == 0
    assert result.loc["Popularity Baseline", "recall_at_k"] == 1


def test_tc11_dashboard_filters():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file("../dashboard/pages/customer_analytics.py", default_timeout=30).run()
    assert not app.exception
    app.segmented_control(key="cust_outcome_filter").set_value("Converted").run()
    assert not app.exception
    engine, _ = get_warehouse_engine()
    expected = pd.read_sql_query("SELECT COUNT(*) AS n FROM dim_session WHERE has_purchase = 1", engine).iloc[0, 0]
    assert expected > 0
    assert app.dataframe[-1].value["total_buys"].gt(0).all()
    app.segmented_control(key="cust_outcome_filter").set_value("Browse Only").run()
    assert not app.exception
    assert app.dataframe[-1].value["total_buys"].eq(0).all()

def test_click_sampling_keeps_selected_sessions_across_chunks(tmp_path):
    from src.data_loader import load_raw_clicks_chunked

    path = tmp_path / "clicks.dat"
    path.write_text(
        "1,2014-04-01,10,0\n2,2014-04-01,20,0\n"
        "1,2014-04-01,11,0\n3,2014-04-01,30,0\n",
        encoding="utf-8",
    )
    clicks = load_raw_clicks_chunked(path, {3}, max_total_sessions=2, chunksize=2)
    assert set(zip(clicks.session_id, clicks.item_id)) == {(1, 10), (1, 11), (3, 30)}
