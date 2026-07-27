"""Smoke test for the normalizer using a fake BoardMeta built from CSV headers.

Usage (from project root):
    python scripts/smoke_normalizer.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.monday.normalizer import deals_to_df, work_orders_to_df
from src.monday.schema import BoardItem, BoardMeta, ColumnValue


def csv_to_items_and_meta(csv_path: Path, skiprows: int = 0) -> tuple[list[BoardItem], BoardMeta]:
    """Build a fake (items, BoardMeta) from a CSV, simulating what the
    Monday API would return after a CSV import."""
    df = pd.read_csv(csv_path, skiprows=skiprows, dtype=str, keep_default_na=False)
    columns = []
    for i, header in enumerate(df.columns):
        col_id = header.lower().replace(" ", "_").replace("(", "").replace(")", "").replace("/", "_").replace(".", "")
        col_id = f"{col_id}_{i}"
        columns.append({"id": col_id, "title": header, "type": "text"})

    items = []
    for i, row in df.iterrows():
        col_values = []
        for j, header in enumerate(df.columns):
            col_id = columns[j]["id"]
            val = row[header]
            col_values.append(ColumnValue(id=col_id, text=val if val else None, value=None))
        items.append(BoardItem(id=str(i), name=str(row.iloc[0]), column_values=col_values))

    meta = BoardMeta(id=999999, name=f"FAKE_{csv_path.stem}", columns=columns)
    return items, meta


def main() -> None:
    data_dir = Path(__file__).resolve().parent.parent / "data"

    deals_path = data_dir / "deals.csv"
    if deals_path.exists():
        print(f"\n[deals] {deals_path}")
        items, meta = csv_to_items_and_meta(deals_path)
        df, caveats = deals_to_df(items, meta)
        print(f"  shape: {df.shape}")
        print(f"  cols:  {list(df.columns)}")
        print(f"  caveats ({len(caveats)}):")
        for c in caveats:
            print(f"   - {c}")
        print(f"\n  head(3):")
        print(df.head(3).to_string(max_cols=8))
    else:
        print(f"[deals] SKIPPED - {deals_path} not found")

    wo_path = data_dir / "work_orders.csv"
    if wo_path.exists():
        print(f"\n[work_orders] {wo_path}")
        items, meta = csv_to_items_and_meta(wo_path, skiprows=1)
        df, caveats = work_orders_to_df(items, meta)
        print(f"  shape: {df.shape}")
        print(f"  cols:  {list(df.columns)}")
        print(f"  caveats ({len(caveats)}):")
        for c in caveats:
            print(f"   - {c}")
    else:
        print(f"[work_orders] SKIPPED - {wo_path} not found")


if __name__ == "__main__":
    main()
