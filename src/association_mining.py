"""Module 4: Apriori Frequent Itemsets, Association Rules & Precision@K/Recall@K Evaluation."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
from mlxtend.frequent_patterns import apriori, association_rules
from mlxtend.preprocessing import TransactionEncoder

from src.data_loader import OUTPUTS_DIR


def extract_baskets_list(
    baskets_df: pd.DataFrame,
    min_basket_size: int = 2,
    top_n_items: int = 350,
) -> list[list[str]]:
    """Keep multi-item baskets filtered to top `top_n_items` frequent items for tractable Apriori."""
    if baskets_df.empty:
        return []
    multi = baskets_df[baskets_df["item_count"] >= min_basket_size]
    raw = [
        list(dict.fromkeys(i.strip() for i in str(row).split(",") if i.strip()))
        for row in (multi if not multi.empty else baskets_df)["items"]
    ]
    top_items = {k for k, _ in Counter(i for b in raw for i in b).most_common(top_n_items)}
    return [filtered for b in raw if len(filtered := [i for i in b if i in top_items]) >= 2]


def build_boolean_matrix(transactions: list[list[str]]) -> pd.DataFrame:
    if not transactions:
        return pd.DataFrame()
    te = TransactionEncoder()
    return pd.DataFrame(te.fit(transactions).transform(transactions, sparse=False), columns=te.columns_)


def mine_association_rules(
    transactions: list[list[str]],
    min_support: float = 0.002,
    min_confidence: float = 0.15,
    min_lift: float = 1.0,
    max_len: int = 3,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    matrix = build_boolean_matrix(transactions)
    if matrix.empty:
        return pd.DataFrame(), pd.DataFrame()

    # Relax support gradually if initial threshold produces only 1-item sets
    support, freq = min_support, pd.DataFrame()
    for _ in range(4):
        freq = apriori(matrix, min_support=support, use_colnames=True, max_len=max_len)
        if not freq.empty and (freq["itemsets"].map(len) >= 2).any():
            break
        support = max(0.0005, support * 0.5)

    if freq.empty:
        return pd.DataFrame(), pd.DataFrame()

    freq_out = freq.assign(
        length=freq["itemsets"].map(len),
        itemset_str=freq["itemsets"].map(lambda s: ", ".join(sorted(map(str, s)))),
    ).drop(columns=["itemsets"]).sort_values("support", ascending=False).reset_index(drop=True)

    if not (freq_out["length"] >= 2).any():
        return freq_out, pd.DataFrame()

    rules = association_rules(freq, metric="confidence", min_threshold=min_confidence)
    if rules.empty:
        rules = association_rules(freq, metric="confidence", min_threshold=0.05)

    if not rules.empty:
        rules = rules[rules["lift"] >= min_lift].copy()
        for col in ("antecedents", "consequents"):
            rules[col] = rules[col].map(lambda s: ", ".join(sorted(map(str, s))))
        rules = rules.sort_values(["confidence", "lift", "support"], ascending=False).reset_index(drop=True)

    return freq_out, rules


def evaluate_recommendations(
    baskets_df: pd.DataFrame,
    top_n_items: int = 350,
    min_support: float = 0.002,
    min_confidence: float = 0.15,
    k: int = 5,
    test_fraction: float = 0.2,
    random_state: int = 42,
) -> pd.DataFrame:
    """Compare Apriori rules vs. popularity baseline on held-out baskets."""
    if k < 1 or not 0 < test_fraction < 1:
        raise ValueError("k must be positive and test_fraction must be between 0 and 1")
    tx = [list(dict.fromkeys(str(items).split(","))) for items in baskets_df["items"]]
    tx = [[i.strip() for i in basket if i.strip()] for basket in tx]
    tx = [basket for basket in tx if len(basket) >= 2]
    if len(tx) < 20:
        return pd.DataFrame([
            {"model": "Apriori Association Rules", "k": k, "precision_at_k": 0.0, "recall_at_k": 0.0, "hit_rate_at_k": 0.0, "evaluated_baskets": 0},
            {"model": "Popularity Baseline", "k": k, "precision_at_k": 0.0, "recall_at_k": 0.0, "hit_rate_at_k": 0.0, "evaluated_baskets": 0},
        ])

    idx = np.random.default_rng(random_state).permutation(len(tx))
    split = max(1, int(len(idx) * (1 - test_fraction)))
    train_tx = [tx[i] for i in idx[:split]]
    test_tx = [tx[i] for i in idx[split:]]

    top_items = {i for i, _ in Counter(i for b in train_tx for i in b).most_common(top_n_items)}
    mining_tx = [[i for i in b if i in top_items] for b in train_tx]
    _, train_rules = mine_association_rules(mining_tx, min_support=min_support, min_confidence=min_confidence)
    popular = [item for item, _ in Counter(i for b in train_tx for i in b).most_common()]

    rule_map: dict[str, list[str]] = {}
    if not train_rules.empty:
        single = train_rules[~train_rules["antecedents"].str.contains(",")]
        for ant, grp in single.groupby("antecedents"):
            items = [c.strip() for cons in grp.sort_values(["confidence", "lift"], ascending=False)["consequents"] for c in str(cons).split(",")]
            rule_map[str(ant)] = [i for i in dict.fromkeys(items) if i != ant]

    results = []
    for name, use_rules in [("Apriori Association Rules", True), ("Popularity Baseline", False)]:
        precs, recs = [], []
        hits = 0
        for basket in test_tx:
            seed, truth = basket[0], set(basket[1:])
            preds = (list(rule_map.get(seed, [])) if use_rules else [p for p in popular if p != seed])[:k]
            matched = len(set(preds) & truth)
            hits += int(matched > 0)
            precs.append(matched / k)
            recs.append(matched / len(truth))

        results.append({
            "model": name,
            "k": k,
            "precision_at_k": round(float(np.mean(precs)), 4),
            "recall_at_k": round(float(np.mean(recs)), 4),
            "hit_rate_at_k": round(hits / len(precs), 4) if precs else 0.0,
            "evaluated_baskets": len(precs),
        })
    return pd.DataFrame(results)


def run_association_mining(
    baskets_df: pd.DataFrame,
    output_dir: Path | str | None = None,
    min_support: float = 0.002,
    min_confidence: float = 0.15,
    top_n_items: int = 350,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    out_dir = Path(output_dir) if output_dir else OUTPUTS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    transactions = extract_baskets_list(baskets_df, min_basket_size=2, top_n_items=top_n_items)
    freq_df, rules_df = mine_association_rules(transactions, min_support=min_support, min_confidence=min_confidence)
    eval_df = evaluate_recommendations(baskets_df, top_n_items=top_n_items, min_support=min_support, min_confidence=min_confidence)

    freq_df.to_csv(out_dir / "frequent_itemsets.csv", index=False)
    rules_df.to_csv(out_dir / "association_rules.csv", index=False)
    eval_df.to_csv(out_dir / "evaluation_metrics.csv", index=False)
    return freq_df, rules_df, eval_df
