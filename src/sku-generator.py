"""
Smart SKU Generator for Bewley Sweeper Service (Step 1 of 2).

Reads a READ-ONLY copy of an exported inventory CSV, cleans messy fields,
assigns unique human-readable Code-128-safe SKUs, and writes a new
cross-reference file (cleaned_inventory.csv) without altering the original.
"""

import csv
import logging
import re
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

# Configure clear, readable status logs so the operator sees what happened
logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Allowed SKU category prefixes mapped from common messy spreadsheet labels
CATEGORY_MAP: Dict[str, str] = {
    "vac": "VAC",
    "vacuum": "VAC",
    "vacuums": "VAC",
    "vacuum parts": "VAC",
    "vacuums & parts": "VAC",
    "jan": "JAN",
    "janitorial": "JAN",
    "janitorial & floor care": "JAN",
    "floor care": "JAN",
    "fds": "FDS",
    "food": "FDS",
    "food service": "FDS",
    "food service supplies": "FDS",
    "acc": "ACC",
    "accessory": "ACC",
    "accessories": "ACC",
    "accessories / misc": "ACC",
    "misc": "ACC",
}

DEFAULT_CODE = "GEN"


def normalize_category(raw_category: str) -> str:
    """
    Convert messy category text into a strict 3-letter SKU prefix.
    Falls back to 'GEN' if blank or unrecognized.
    """
    if not raw_category:
        return DEFAULT_CODE

    cleaned = raw_category.strip().lower()
    if cleaned in CATEGORY_MAP:
        return CATEGORY_MAP[cleaned]

    # Partial keyword fallback handles variations like "commercial vacuums"
    if "vac" in cleaned:
        return "VAC"
    if "jan" in cleaned or "floor" in cleaned:
        return "JAN"
    if "food" in cleaned:
        return "FDS"
    if "acc" in cleaned or "misc" in cleaned:
        return "ACC"

    return DEFAULT_CODE


def normalize_brand_code(raw_brand: str) -> str:
    """
    Create a 3-character uppercase alphanumeric brand code safe for Code 128 barcodes.
    Strips punctuation/symbols (quotes, slashes, ampersands, spaces) and falls back to 'GEN'.
    """
    if not raw_brand:
        return DEFAULT_CODE

    # Strip everything except letters and digits so scanners never hit control characters
    alphanumeric = re.sub(r"[^A-Za-z0-9]", "", raw_brand).upper()
    if not alphanumeric:
        return DEFAULT_CODE

    # Pad short names (like '3M') with 'X' so every brand block has uniform 3-char alignment
    return alphanumeric[:3].ljust(3, "X")


def is_blank_row(row: Dict[str, str]) -> bool:
    """Return True if every cell in the CSV row is empty or whitespace."""
    return all(not (value or "").strip() for value in row.values())


def generate_skus(rows: List[Dict[str, str]]) -> Tuple[List[Dict[str, str]], int]:
    """
    Assign unique SKUs in the format CAT-BRAND-0001.

    Uses a per-(category, brand) counter AND a global seen-SKUs guard so
    duplicate items or repeated names can never produce a duplicate SKU.

    Returns:
        (cleaned_rows, skipped_blank_count)
    """
    cleaned_rows: List[Dict[str, str]] = []
    counters: Dict[Tuple[str, str], int] = defaultdict(int)
    seen_skus = set()
    skipped_blanks = 0

    for row_index, raw_row in enumerate(rows, start=2):  # start=2 accounts for header row
        if is_blank_row(raw_row):
            skipped_blanks += 1
            logger.info("Row %d: Blank row detected and safely skipped.", row_index)
            continue

        old_id = (raw_row.get("old_id") or "").strip()
        raw_brand = (raw_row.get("brand") or "").strip()
        raw_category = (raw_row.get("category") or "").strip()
        product_name = (raw_row.get("product_name") or "").strip()
        price = (raw_row.get("price") or "").strip()

        cat_code = normalize_category(raw_category)
        brand_code = normalize_brand_code(raw_brand)

        # Increment sequence number until guaranteed unique
        key = (cat_code, brand_code)
        while True:
            counters[key] += 1
            candidate_sku = f"{cat_code}-{brand_code}-{counters[key]:04d}"
            if candidate_sku not in seen_skus:
                seen_skus.add(candidate_sku)
                break

        cleaned_rows.append(
            {
                "new_sku": candidate_sku,
                "old_id": old_id,
                "sku_category": cat_code,
                "brand_code": brand_code,
                "brand": raw_brand,
                "category": raw_category,
                "product_name": product_name,
                "price": price,
            }
        )

    return cleaned_rows, skipped_blanks


def process_inventory_csv(input_path: Path, output_path: Path) -> Tuple[int, int]:
    """
    Safely read from input_path and write the cross-reference table to output_path.
    Refuses to overwrite the source file in place.
    """
    resolved_in = input_path.resolve()
    resolved_out = output_path.resolve()

    if resolved_in == resolved_out:
        raise ValueError(
            "Safety block: Output file path cannot be the same as the input file path."
        )

    if not resolved_in.exists():
        raise FileNotFoundError(
            f"Input file not found: {resolved_in}. Please place a COPY of your CSV there."
        )

    # utf-8-sig automatically strips Excel's hidden BOM marker if present
    with resolved_in.open(mode="r", encoding="utf-8-sig", newline="") as infile:
        reader = csv.DictReader(infile)
        if not reader.fieldnames:
            raise ValueError("Input CSV appears to be empty or missing a header row.")
        raw_rows = list(reader)

    cleaned_rows, skipped_blanks = generate_skus(raw_rows)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "new_sku",
        "old_id",
        "sku_category",
        "brand_code",
        "brand",
        "category",
        "product_name",
        "price",
    ]
    with resolved_out.open(mode="w", encoding="utf-8", newline="") as outfile:
        writer = csv.DictWriter(outfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(cleaned_rows)

    logger.info(
        "Success! Wrote %d clean items to %s (skipped %d blank rows).",
        len(cleaned_rows),
        resolved_out,
        skipped_blanks,
    )
    return len(cleaned_rows), skipped_blanks


if __name__ == "__main__":
    base_dir = Path(__file__).resolve().parent.parent
    raw_file = base_dir / "data" / "raw_inventory.csv"
    clean_file = base_dir / "data" / "cleaned_inventory.csv"
    process_inventory_csv(raw_file, clean_file)
