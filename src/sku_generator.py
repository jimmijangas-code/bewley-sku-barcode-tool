"""
Smart SKU Generator for Bewley Sweeper Service.

Reads a READ-ONLY copy of an exported inventory CSV, trims header spaces,
validates required columns, blocks duplicate old_ids, records every
assigned old_id -> new_sku pair permanently in data/sku_map.csv (never
dropping removed items), and writes a fresh cleaned_inventory.csv.
"""

import csv
import logging
import re
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = {"old_id", "brand", "category", "product_name", "price"}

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

# Explicit brand overrides prevent collisions like Sanitaire vs. San Jamar
BRAND_MAP: Dict[str, str] = {
    "sanitaire": "SAN",
    "san jamar": "SNJ",
    "oreck": "ORK",
    "o'reilly": "ORL",
    "proteam": "PRO",
    "crown": "CRN",
    "3m": "3MX",
}

DEFAULT_CODE = "GEN"


def normalize_category(raw_category: str) -> str:
    if not raw_category:
        return DEFAULT_CODE
    cleaned = raw_category.strip().lower()
    if cleaned in CATEGORY_MAP:
        return CATEGORY_MAP[cleaned]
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
    if not raw_brand:
        return DEFAULT_CODE
    lowered = raw_brand.strip().lower()
    for name, code in BRAND_MAP.items():
        if lowered == name or lowered.startswith(name):
            return code
    alphanumeric = re.sub(r"[^A-Za-z0-9]", "", raw_brand).upper()
    if not alphanumeric:
        return DEFAULT_CODE
    return alphanumeric[:3].ljust(3, "X")


def is_blank_row(row: Dict[str, str]) -> bool:
    return all(not (value or "").strip() for value in row.values())


def load_sku_map(map_path: Path) -> Dict[str, str]:
    """Load the permanent old_id -> new_sku registry (never drops deleted items)."""
    mapping: Dict[str, str] = {}
    if not map_path.exists():
        return mapping

    with map_path.open(mode="r", encoding="utf-8-sig", newline="") as infile:
        reader = csv.DictReader(infile, skipinitialspace=True)
        reader.fieldnames = [n.strip() for n in reader.fieldnames or []]
        for row in reader:
            old_id = (row.get("old_id") or "").strip()
            new_sku = (row.get("new_sku") or "").strip()
            if old_id and new_sku:
                mapping[old_id] = new_sku
    return mapping


def save_sku_map(map_path: Path, mapping: Dict[str, str]) -> None:
    """Persist every old_id -> new_sku pair ever assigned."""
    map_path.parent.mkdir(parents=True, exist_ok=True)
    with map_path.open(mode="w", encoding="utf-8", newline="") as outfile:
        writer = csv.DictWriter(outfile, fieldnames=["old_id", "new_sku"])
        writer.writeheader()
        for old_id, new_sku in mapping.items():
            writer.writerow({"old_id": old_id, "new_sku": new_sku})


def validate_headers(fieldnames: Optional[List[str]]) -> None:
    if not fieldnames:
        raise ValueError("Input CSV appears to be empty or missing a header row.")
    normalized = {name.strip() for name in fieldnames if name}
    missing = sorted(REQUIRED_COLUMNS - normalized)
    if missing:
        raise ValueError(
            f"Input CSV is missing required column(s): {', '.join(missing)}. "
            f"Check capitalization and spelling (expected: {', '.join(sorted(REQUIRED_COLUMNS))})."
        )


def generate_skus(
    rows: List[Dict[str, str]],
    existing_map: Optional[Dict[str, str]] = None,
) -> Tuple[List[Dict[str, str]], int]:
    cleaned_rows: List[Dict[str, str]] = []
    counters: Dict[Tuple[str, str], int] = defaultdict(int)
    sku_map: Dict[str, str] = dict(existing_map) if existing_map else {}
    seen_skus = set(sku_map.values())
    seen_old_ids = set()
    skipped_blanks = 0

    for row_index, raw_row in enumerate(rows, start=2):
        if is_blank_row(raw_row):
            skipped_blanks += 1
            logger.info("Row %d: Blank row detected and safely skipped.", row_index)
            continue

        old_id = (raw_row.get("old_id") or "").strip()
        if not old_id:
            raise ValueError(f"Missing old_id at row {row_index}.")
        if old_id:
            if old_id in seen_old_ids:
                raise ValueError(
                    f"Duplicate old_id '{old_id}' found at row {row_index}. "
                    "Fix duplicate IDs in your spreadsheet before generating SKUs."
                )
            seen_old_ids.add(old_id)

        raw_brand = (raw_row.get("brand") or "").strip()
        raw_category = (raw_row.get("category") or "").strip()
        product_name = (raw_row.get("product_name") or "").strip()
        price = (raw_row.get("price") or "").strip()

        cat_code = normalize_category(raw_category)
        brand_code = normalize_brand_code(raw_brand)

        # Reuse permanent SKU if this old_id was ever assigned before
        if old_id and old_id in sku_map:
            candidate_sku = sku_map[old_id]
        else:
            key = (cat_code, brand_code)
            while True:
                counters[key] += 1
                candidate_sku = f"{cat_code}-{brand_code}-{counters[key]:04d}"
                if candidate_sku not in seen_skus:
                    seen_skus.add(candidate_sku)
                    break
            if old_id:
                sku_map[old_id] = candidate_sku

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

    # Mutate caller's dict in place only if one was passed in
    if existing_map is not None:
        existing_map.update(sku_map)

    return cleaned_rows, skipped_blanks


def process_inventory_csv(
    input_path: Path,
    output_path: Path,
    master_map_path: Optional[Path] = None,
) -> Tuple[int, int]:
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

    map_path = (master_map_path or (resolved_out.parent / "sku_map.csv")).resolve()
    sku_map = load_sku_map(map_path)

    with resolved_in.open(mode="r", encoding="utf-8-sig", newline="") as infile:
        reader = csv.DictReader(infile, skipinitialspace=True)
        reader.fieldnames = [n.strip() for n in reader.fieldnames or []]
        validate_headers(reader.fieldnames)
        raw_rows = list(reader)

    cleaned_rows, skipped_blanks = generate_skus(raw_rows, existing_map=sku_map)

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

    save_sku_map(map_path, sku_map)

    logger.info(
        "Success! Wrote %d clean items to %s (skipped %d blank rows, %d total SKUs recorded in %s).",
        len(cleaned_rows),
        resolved_out,
        skipped_blanks,
        len(sku_map),
        map_path,
    )
    return len(cleaned_rows), skipped_blanks


if __name__ == "__main__":
    base_dir = Path(__file__).resolve().parent.parent
    process_inventory_csv(
        base_dir / "data" / "raw_inventory.csv",
        base_dir / "data" / "cleaned_inventory.csv",
        base_dir / "data" / "sku_map.csv",
    )
