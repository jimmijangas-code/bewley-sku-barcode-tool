"""
Printable Code 128 Barcode Label Maker for Bewley Sweeper Service (Step 2 of 2).

Reads data/cleaned_inventory.csv (read-only) and generates a print-ready
US Letter PDF (data/printable_labels.pdf) formatted to standard 30-up
label sheets (Avery 5160 compatible: 3 columns x 10 rows, 2.625" x 1.0").
"""

import csv
import logging
from pathlib import Path
from typing import Dict, List, Tuple

from reportlab.graphics.barcode import code128
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Standard Avery 5160 / 30-up US Letter sheet geometry (inches)
PAGE_WIDTH, PAGE_HEIGHT = letter
COLS = 3
ROWS = 10
LABELS_PER_PAGE = COLS * ROWS

LABEL_WIDTH = 2.625 * inch
LABEL_HEIGHT = 1.0 * inch
MARGIN_LEFT = 0.1875 * inch
MARGIN_TOP = 0.5 * inch
HORIZONTAL_GAP = 0.125 * inch
VERTICAL_GAP = 0.0 * inch

# Character cap so long product names never spill outside a 2.625" sticker
MAX_NAME_CHARS = 34


def truncate_text(text: str, max_chars: int = MAX_NAME_CHARS) -> str:
    """Shorten overly long product names with ellipsis so labels stay clean."""
    cleaned = (text or "").strip()
    if len(cleaned) <= max_chars:
        return cleaned
    return cleaned[: max_chars - 3].rstrip() + "..."


def format_price(raw_price: str) -> str:
    """Format price consistently as $XX.XX, or return empty string if missing."""
    cleaned = (raw_price or "").strip().replace("$", "").replace(",", "")
    if not cleaned:
        return ""
    try:
        return f"${float(cleaned):.2f}"
    except ValueError:
        # Keep non-numeric text (e.g., 'CALL') rather than crashing
        return cleaned


def draw_single_label(
    c: canvas.Canvas,
    x: float,
    y: float,
    sku: str,
    product_name: str,
    price: str,
) -> None:
    """
    Draw one self-contained barcode sticker with bottom-left corner at (x, y).
    """
    padding_x = 0.12 * inch
    center_x = x + (LABEL_WIDTH / 2)

    # 1. Product Name (top line)
    c.setFont("Helvetica-Bold", 7.5)
    display_name = truncate_text(product_name)
    c.drawCentredString(center_x, y + LABEL_HEIGHT - 0.18 * inch, display_name)

    # 2. Vector Code 128 Barcode (crisp at any printer DPI)
    barcode_height = 0.42 * inch
    # Adjust bar width slightly for longer SKUs so bars always fit inside margins
    bar_width = 0.0115 * inch if len(sku) <= 14 else 0.0095 * inch
    barcode = code128.Code128(
        sku,
        barHeight=barcode_height,
        barWidth=bar_width,
        humanReadable=False,
    )
    barcode_x = center_x - (barcode.width / 2)
    barcode_y = y + 0.28 * inch
    barcode.drawOn(c, barcode_x, barcode_y)

    # 3. Bottom line: Human-readable SKU on left, Price on right
    c.setFont("Helvetica", 7.5)
    c.drawString(x + padding_x, y + 0.10 * inch, sku)

    formatted_price = format_price(price)
    if formatted_price:
        c.setFont("Helvetica-Bold", 7.5)
        c.drawRightString(x + LABEL_WIDTH - padding_x, y + 0.10 * inch, formatted_price)


def load_cleaned_items(input_path: Path) -> Tuple[List[Dict[str, str]], int]:
    """Read cleaned_inventory.csv and filter out any rows missing a valid new_sku."""
    if not input_path.exists():
        raise FileNotFoundError(
            f"Cleaned inventory file not found: {input_path}. Run Step 1 (sku_generator.py) first."
        )

    valid_items: List[Dict[str, str]] = []
    skipped_count = 0

    with input_path.open(mode="r", encoding="utf-8-sig", newline="") as infile:
        reader = csv.DictReader(infile)
        if not reader.fieldnames or "new_sku" not in reader.fieldnames:
            raise ValueError("Input CSV must contain a 'new_sku' column.")

        for row_num, row in enumerate(reader, start=2):
            sku = (row.get("new_sku") or "").strip()
            if not sku:
                skipped_count += 1
                logger.warning("Row %d: Missing 'new_sku'—skipped label.", row_num)
                continue
            valid_items.append(row)

    return valid_items, skipped_count


def generate_labels_pdf(input_path: Path, output_path: Path) -> Tuple[int, int]:
    """
    Generate a multi-page Code 128 barcode label PDF from cleaned_inventory.csv.

    Returns:
        (labels_written, skipped_rows)
    """
    resolved_in = input_path.resolve()
    resolved_out = output_path.resolve()

    if resolved_in == resolved_out:
        raise ValueError(
            "Safety block: Output PDF path cannot be the same as the input CSV path."
        )

    items, skipped_count = load_cleaned_items(resolved_in)
    if not items:
        raise ValueError("No valid items with SKUs found to generate labels.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(resolved_out), pagesize=letter)
    c.setTitle("Bewley Sweeper Service - Printable Barcode Labels")

    for index, item in enumerate(items):
        if index > 0 and index % LABELS_PER_PAGE == 0:
            c.showPage()

        pos_on_page = index % LABELS_PER_PAGE
        col = pos_on_page % COLS
        row = pos_on_page // COLS

        x = MARGIN_LEFT + col * (LABEL_WIDTH + HORIZONTAL_GAP)
        y = PAGE_HEIGHT - MARGIN_TOP - (row + 1) * LABEL_HEIGHT - (row * VERTICAL_GAP)

        draw_single_label(
            c=c,
            x=x,
            y=y,
            sku=(item.get("new_sku") or "").strip(),
            product_name=(item.get("product_name") or "").strip(),
            price=(item.get("price") or "").strip(),
        )

    c.save()
    total_pages = ((len(items) - 1) // LABELS_PER_PAGE) + 1
    logger.info(
        "Success! Generated %d barcode labels across %d page(s) at %s (skipped %d rows).",
        len(items),
        total_pages,
        resolved_out,
        skipped_count,
    )
    return len(items), skipped_count


if __name__ == "__main__":
    base_dir = Path(__file__).resolve().parent.parent
    cleaned_csv = base_dir / "data" / "cleaned_inventory.csv"
    output_pdf = base_dir / "data" / "printable_labels.pdf"
    generate_labels_pdf(cleaned_csv, output_pdf)
