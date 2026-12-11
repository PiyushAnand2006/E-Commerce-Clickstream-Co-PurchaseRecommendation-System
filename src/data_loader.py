"""Module 1: Chunked Yoochoose clickstream & purchase loader."""

from __future__ import annotations

from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
OUTPUTS_DIR = BASE_DIR / "outputs"

CLICK_COLUMNS = ["session_id", "timestamp", "item_id", "category"]
BUY_COLUMNS = ["session_id", "timestamp", "item_id", "price", "quantity"]


def load_raw_buys(buys_path: Path | str | None = None, nrows: int | None = None) -> pd.DataFrame:
    path = Path(buys_path) if buys_path else RAW_DIR / "yoochoose-buys.dat"
    return pd.read_csv(
        path,
        header=None,
        names=BUY_COLUMNS,
        dtype={"session_id": "Int64", "item_id": "Int64", "price": "float64", "quantity": "Int64"},
        nrows=nrows,
    )


def load_raw_clicks_chunked(
    clicks_path: Path | str | None = None,
    target_session_ids: set[int] | None = None,
    max_total_sessions: int = 80_000,
    chunksize: int = 250_000,
) -> pd.DataFrame:
    """Read clicks in chunks, keeping `target_session_ids` plus browse sessions up to `max_total_sessions`."""
    path = Path(clicks_path) if clicks_path else RAW_DIR / "yoochoose-clicks.dat"
    target_set = set(target_session_ids or ())
    max_browse = max(0, max_total_sessions - len(target_set))
    seen_browse: set[int] = set()
    kept: list[pd.DataFrame] = []

    reader = pd.read_csv(
        path,
        header=None,
        names=CLICK_COLUMNS,
        dtype={"session_id": "Int64", "item_id": "Int64", "category": "str"},
        chunksize=chunksize,
        low_memory=False,
    )
    for chunk in reader:
        in_target = chunk["session_id"].isin(target_set) if target_set else pd.Series(False, index=chunk.index)
        if in_target.any():
            kept.append(chunk[in_target])

        if len(seen_browse) < max_browse:
            non_target = chunk[~in_target]
            candidates = [int(s) for s in non_target["session_id"].dropna().unique() if int(s) not in seen_browse]
            picked = set(candidates[: max_browse - len(seen_browse)])
            if picked:
                seen_browse.update(picked)
                kept.append(non_target[non_target["session_id"].isin(picked)])
        elif not target_set:
            break

    return pd.concat(kept, ignore_index=True) if kept else pd.DataFrame(columns=CLICK_COLUMNS)


def load_sample_datasets(
    max_total_sessions: int = 75_000,
    min_buy_sessions: int = 25_000,
    clicks_path: Path | str | None = None,
    buys_path: Path | str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load linked clickstream and purchase samples, prioritizing multi-item baskets for Apriori."""
    buys_df = load_raw_buys(buys_path)
    counts = buys_df.groupby("session_id")["item_id"].nunique()
    selected = counts[counts >= 2].index.astype(int).tolist()[:min_buy_sessions]
    if len(selected) < min_buy_sessions:
        selected.extend(counts[counts == 1].index.astype(int).tolist()[: min_buy_sessions - len(selected)])

    target_set = set(selected)
    buys_sample = buys_df[buys_df["session_id"].isin(target_set)].copy()
    clicks_sample = load_raw_clicks_chunked(clicks_path, target_set, max_total_sessions)
    return clicks_sample, buys_sample


def summarize_raw_data(clicks_df: pd.DataFrame, buys_df: pd.DataFrame) -> dict[str, int]:
    return {
        "raw_click_rows": len(clicks_df),
        "raw_buy_rows": len(buys_df),
        "raw_click_sessions": int(clicks_df["session_id"].nunique()),
        "raw_buy_sessions": int(buys_df["session_id"].nunique()),
        "raw_unique_clicked_items": int(clicks_df["item_id"].nunique()),
        "raw_unique_bought_items": int(buys_df["item_id"].nunique()),
    }
