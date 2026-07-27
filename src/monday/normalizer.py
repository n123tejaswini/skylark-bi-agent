"""Normalize Monday.com board items into typed, analysis-ready DataFrames.

Transforms raw :class:`BoardItem` lists into clean pandas DataFrames with
data-quality caveats suitable for Streamlit display.

Note: the original Work Orders CSV download has a junk first row; the real
headers are on row 2. Monday's API import is clean, but defensive sector
filtering is still applied.
"""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from src.monday.schema import BoardItem, BoardMeta

__all__ = ["deals_to_df", "work_orders_to_df", "KNOWN_SECTORS", "SECTOR_ALIASES"]

KNOWN_SECTORS = frozenset(
    {
        "Renewables", "Mining", "Railways", "Powerline", "Construction",
        "DSP", "Tender", "Others", "Manufacturing", "Security and Surveillance",
        "Aviation",
    }
)
SECTOR_ALIASES = {
    "renewable": "Renewables", "renewables": "Renewables",
    "power line": "Powerline", "powerline": "Powerline",
    "railway": "Railways", "mine": "Mining", "mining": "Mining",
}
KNOWN_DEAL_STAGES = frozenset(
    {
        "A. Lead Generated", "B. Sales Qualified Leads", "C. Demo Done",
        "D. Feasibility", "E. Proposal/Commercials Sent", "F. Negotiations",
        "G. Project Won", "H. Work Order Received", "I. POC", "J. Invoice sent",
        "K. Amount Accrued", "L. Project Lost", "M. Projects On Hold",
        "N. Not relevant at the moment", "O. Not Relevant at all",
        "Project Completed",
    }
)
KNOWN_DEAL_STATUSES = frozenset({"Won", "Dead", "Open", "On Hold"})
PROBABILITY_MAP = {"High": 1.0, "Medium": 0.5, "Low": 0.2}
QTY_UNIT_REGEX = re.compile(
    r"\s*(HA|KM|NOS|M|UNITS|SQ.?KM|AC|SITES)\s*$", re.IGNORECASE,
)
LEAKED_HEADERS = frozenset(
    {
        "Sector/service", "Deal Stage", "Deal Status", "Closure Probability",
        "Product deal", "Created Date",
    }
)
DEAL_COLUMN_RENAMES = {
    "Name": "deal_name", "Owner Code": "owner_code", "Client Code": "client_code",
    "Deal Status": "deal_status", "Close Date A": "close_date_a",
    "Closure Probability": "closure_probability",
    "Masked Deal Value": "masked_deal_value",
    "Tentative Close Date": "tentative_close_date", "Deal Stage": "deal_stage",
    "Product deal": "product_deal", "Sector/service": "sector_service",
    "Created Date": "created_date",
}
WO_COLUMN_RENAMES = dict(
    [
        ("Name", "deal_name"), ("Customer Code", "customer_code"),
        ("Serial No", "serial_no"), ("Nature of Work", "nature_of_work"),
        ("Execution Status", "execution_status"),
        ("Data Delivery Date", "data_delivery_date"),
        ("Date of PO/LOI", "date_of_po_loi"), ("Document Type", "document_type"),
        ("Probable Start Date", "probable_start_date"),
        ("Probable End Date", "probable_end_date"), ("Sector", "sector"),
        ("Type of Work", "type_of_work"), ("Software Platform", "software_platform"),
        ("Last Invoice Date", "last_invoice_date"),
        ("Latest Invoice No", "latest_invoice_no"),
        ("Amount Excl GST", "amount_excl_gst"), ("Amount Incl GST", "amount_incl_gst"),
        ("Billed Value Excl GST", "billed_value_excl_gst"),
        ("Billed Value Incl GST", "billed_value_incl_gst"),
        ("Collected Amount", "collected_amount"),
        ("Amount to be Billed Excl GST", "amount_to_be_billed_excl_gst"),
        ("Amount to be Billed Incl GST", "amount_to_be_billed_incl_gst"),
        ("Amount Receivable", "amount_receivable"),
        ("AR Priority Account", "ar_priority_account"), ("Qty by Ops", "qty_by_ops"),
        ("Qty as per PO", "qty_as_per_po"), ("Qty Billed", "qty_billed"),
        ("Balance Qty", "balance_qty"), ("Invoice Status", "invoice_status"),
        ("Expected Billing Month", "expected_billing_month"),
        ("Actual Billing Month", "actual_billing_month"),
        ("Actual Collection Month", "actual_collection_month"),
        ("WO Status Billed", "wo_status_billed"),
        ("Collection Status", "collection_status"),
        ("Collection Date", "collection_date"), ("Billing Status", "billing_status"),
    ]
)
DEAL_DATE_COLS = ("close_date_a", "tentative_close_date", "created_date")
WO_DATE_COLS = (
    "data_delivery_date", "date_of_po_loi", "probable_start_date",
    "probable_end_date", "last_invoice_date", "expected_billing_month",
    "actual_billing_month", "actual_collection_month", "collection_date",
)
WO_AMOUNT_COLS = (
    "amount_excl_gst", "amount_incl_gst", "billed_value_excl_gst",
    "billed_value_incl_gst", "collected_amount", "amount_to_be_billed_excl_gst",
    "amount_to_be_billed_incl_gst", "amount_receivable",
)
WO_QTY_COLS = ("qty_by_ops", "qty_as_per_po", "qty_billed", "balance_qty")
WON_STAGES = frozenset(
    {
        "G. Project Won", "H. Work Order Received", "I. POC", "J. Invoice sent",
        "K. Amount Accrued", "Project Completed",
    }
)
DEAD_STAGES = frozenset(
    {
        "L. Project Lost", "N. Not relevant at the moment",
        "O. Not Relevant at all",
    }
)
STUCK_STATUSES = frozenset(
    {"Not Started", "Pause / struck", "Details pending from Client"}
)


def _id_to_canonical(
    columns: list[dict[str, str]], renames: dict[str, str],
) -> dict[str, str]:
    """Map Monday column ids to canonical names via board metadata titles."""
    return {
        col["id"]: renames[col["title"]]
        for col in columns if col.get("title") in renames
    }


def _flatten_items(items: list[BoardItem]) -> pd.DataFrame:
    """Flatten nested board items into a wide DataFrame keyed by column id."""
    rows: list[dict[str, Any]] = []
    for item in items:
        row: dict[str, Any] = {
            "monday_item_id": item.id,
            "deal_name": item.name,
            "item_created_at": item.created_at,
        }
        for cv in item.column_values:
            row[cv.id] = cv.text
        rows.append(row)
    return pd.DataFrame(rows)


def _strip_string_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Strip leading and trailing whitespace from string columns."""
    out = df.copy()
    for col in out.select_dtypes(include="object").columns:
        out[col] = out[col].astype("string").str.strip()
    return out


def _apply_sector_aliases(series: pd.Series) -> pd.Series:
    """Resolve sector aliases case-insensitively."""
    mapped = series.astype("string").str.strip().str.lower().map(SECTOR_ALIASES)
    return series.where(mapped.isna(), mapped)


def _coerce_currency(series: pd.Series) -> pd.Series:
    """Coerce currency strings to float, treating blanks as NaN."""
    cleaned = (
        series.astype("string")
        .str.replace(",", "", regex=False)
        .str.replace("\u20b9", "", regex=False)
        .str.replace("INR", "", case=False, regex=False)
        .str.strip()
        .replace({"": pd.NA, "<NA>": pd.NA})
    )
    return pd.to_numeric(cleaned, errors="coerce")


def _coerce_qty(series: pd.Series) -> pd.Series:
    """Strip unit suffixes from quantity strings and coerce to numeric."""
    cleaned = series.astype("string").str.strip().str.replace(
        QTY_UNIT_REGEX, "", regex=True,
    )
    return pd.to_numeric(cleaned, errors="coerce")


def _parse_dates(df: pd.DataFrame, columns: tuple[str, ...]) -> pd.DataFrame:
    """Parse date columns with mixed formats."""
    out = df.copy()
    for col in columns:
        if col in out.columns:
            out[col] = pd.to_datetime(out[col], errors="coerce", format="mixed")
    return out


def _drop_internal_cols(df: pd.DataFrame) -> pd.DataFrame:
    """Remove internal flattening columns not part of the stable schema."""
    drop = [c for c in ("monday_item_id", "item_created_at") if c in df.columns]
    return df.drop(columns=drop)


def _filter_sector(
    df: pd.DataFrame,
    column: str,
    *,
    check_leaked_headers: bool = False,
) -> tuple[pd.DataFrame, int, int]:
    """Drop leaked headers and unknown sectors; return (df, n_headers, n_unknown)."""
    n_headers = 0
    if column not in df.columns:
        return df, 0, 0
    if check_leaked_headers:
        header_mask = df[column].isin(LEAKED_HEADERS)
        n_headers = int(header_mask.sum())
        df = df.loc[~header_mask].copy()
    df[column] = _apply_sector_aliases(df[column])
    unknown_mask = ~df[column].isin(KNOWN_SECTORS)
    n_unknown = int(unknown_mask.sum())
    return df.loc[~unknown_mask].copy(), n_headers, n_unknown


def _build_deal_caveats(
    *, n_header_rows: int, n_unknown_sector: int, df: pd.DataFrame,
) -> list[str]:
    """Build human-readable data-quality caveats for deals."""
    caveats: list[str] = []
    if n_header_rows:
        caveats.append(f"Dropped {n_header_rows} rows with leaked headers")
    if n_unknown_sector:
        caveats.append(f"Dropped {n_unknown_sector} rows with unknown sector")
    if df.empty:
        return caveats
    if "closure_probability" in df.columns:
        miss_prob = df["closure_probability"].isna().mean()
        if miss_prob > 0.30:
            caveats.append(f"{miss_prob:.0%} of deals have no probability assigned")
    if "masked_deal_value" in df.columns:
        miss_val = df["masked_deal_value"].isna().mean()
        if miss_val > 0.30:
            caveats.append(f"{miss_val:.0%} of deals have no deal value")
    return caveats


def _build_wo_caveats(*, n_unknown_sector: int, df: pd.DataFrame) -> list[str]:
    """Build human-readable data-quality caveats for work orders."""
    caveats: list[str] = []
    if n_unknown_sector:
        caveats.append(f"Dropped {n_unknown_sector} rows with unknown sector")
    if df.empty:
        return caveats
    if "amount_receivable" in df.columns and "collection_date" in df.columns:
        n_recv = int(
            ((df["amount_receivable"] > 0) & df["collection_date"].isna()).sum()
        )
        if n_recv > 5:
            caveats.append(
                f"{n_recv} work orders have amount_receivable > 0 "
                "but no collection date"
            )
    stuck = int(df["is_stuck"].sum()) if "is_stuck" in df.columns else 0
    if stuck:
        caveats.append(
            f"{stuck} work orders are stuck "
            "(On Hold / Pause / Not Started > 30 days)"
        )
    return caveats


def deals_to_df(
    items: list[BoardItem], board_meta: BoardMeta,
) -> tuple[pd.DataFrame, list[str]]:
    """Convert raw monday.com Deals items to a clean, typed DataFrame.

    Returns (df, caveats) where caveats is a list of human-readable
    data-quality warnings suitable for display in a Streamlit info box.
    """
    # API returns nested column_values; wide form is required for pandas ops.
    df = _flatten_items(items)
    df = df.rename(columns=_id_to_canonical(board_meta.columns, DEAL_COLUMN_RENAMES))
    # CSV import left leading/trailing whitespace in text fields.
    df = _strip_string_columns(df)

    n_header_rows = n_unknown_sector = 0
    if "sector_service" in df.columns:
        # Leaked header rows masquerade as data in the sector column.
        df, n_header_rows, n_unknown_sector = _filter_sector(
            df, "sector_service", check_leaked_headers=True,
        )

    if "masked_deal_value" in df.columns:
        # Masked values arrive as formatted strings with commas.
        df["masked_deal_value"] = _coerce_currency(df["masked_deal_value"])
    if "closure_probability" in df.columns:
        # Agent needs numeric weighting, not categorical strings.
        df["closure_probability"] = (
            df["closure_probability"].astype("string").str.strip().map(PROBABILITY_MAP)
        )

    # Item timestamp is the best fallback when the Created Date column is empty.
    df = _parse_dates(df, DEAL_DATE_COLS)
    if "created_date" in df.columns and "item_created_at" in df.columns:
        fallback = pd.to_datetime(df["item_created_at"], errors="coerce", format="mixed")
        df["created_date"] = df["created_date"].fillna(fallback)

    # Duplicate imports from messy CSV.
    dedupe = [c for c in ("deal_name", "client_code", "created_date") if c in df.columns]
    if dedupe:
        df = df.drop_duplicates(subset=dedupe, keep="first")

    if "masked_deal_value" in df.columns and "closure_probability" in df.columns:
        df["weighted_value"] = df["masked_deal_value"] * df["closure_probability"]
    if "deal_status" in df.columns and "deal_stage" in df.columns:
        df["is_won"] = (df["deal_status"] == "Won") | df["deal_stage"].isin(WON_STAGES)
        df["is_dead"] = (df["deal_status"] == "Dead") | df["deal_stage"].isin(DEAD_STAGES)
        df["is_open"] = ~df["is_won"] & ~df["is_dead"]
    if "created_date" in df.columns:
        df["fiscal_quarter"] = df["created_date"].dt.to_period("Q")

    caveats = _build_deal_caveats(
        n_header_rows=n_header_rows, n_unknown_sector=n_unknown_sector, df=df,
    )
    return _drop_internal_cols(df), caveats


def work_orders_to_df(
    items: list[BoardItem], board_meta: BoardMeta,
) -> tuple[pd.DataFrame, list[str]]:
    """Convert raw monday.com Work Orders items to a clean DataFrame."""
    df = _flatten_items(items)
    df = df.rename(columns=_id_to_canonical(board_meta.columns, WO_COLUMN_RENAMES))
    df = _strip_string_columns(df)

    n_unknown_sector = 0
    if "sector" in df.columns:
        # Defensive allowlist even though WO import was cleaner than deals.
        df, _, n_unknown_sector = _filter_sector(df, "sector")

    for col in WO_AMOUNT_COLS:
        if col in df.columns:
            # API text may still arrive as strings.
            df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in WO_QTY_COLS:
        if col in df.columns:
            # Values like "5360 HA" break aggregation.
            df[col] = _coerce_qty(df[col])

    # Mixed date formats from manual entry.
    df = _parse_dates(df, WO_DATE_COLS)
    dedupe = [c for c in ("serial_no", "deal_name") if c in df.columns]
    if dedupe:
        df = df.drop_duplicates(subset=dedupe, keep="first")

    today = pd.Timestamp.today().normalize()
    if "date_of_po_loi" in df.columns:
        df["days_since_po"] = (today - df["date_of_po_loi"]).dt.days
    if "execution_status" in df.columns and "days_since_po" in df.columns:
        df["is_stuck"] = df["execution_status"].isin(STUCK_STATUSES) & (
            df["days_since_po"] > 30
        )
    if "amount_receivable" in df.columns and "last_invoice_date" in df.columns:
        df["is_overdue_receivable"] = (df["amount_receivable"] > 0) & (
            df["last_invoice_date"] < today - pd.Timedelta(days=90)
        )
    if "collected_amount" in df.columns and "amount_incl_gst" in df.columns:
        df["collection_efficiency"] = df["collected_amount"] / df["amount_incl_gst"]

    caveats = _build_wo_caveats(n_unknown_sector=n_unknown_sector, df=df)
    return _drop_internal_cols(df), caveats
