"""
One-Command Runner for the Bewley Sweeper Service SKU & Barcode Label Tool.

Chains Step 1 (sku_generator) and Step 2 (label_generator) in sequence:
  1. Reads a READ-ONLY copy of data/raw_inventory.csv
  2. Writes clean SKUs to data/cleaned_inventory.csv
  3. Generates printable Code 128 labels at data/printable_labels.pdf

Neither step modifies or overwrites the original input CSV.
"""

import logging
import sys
from pathlib import Path

from src.label_generator import generate_labels_pdf
from src.sku_generator import process_inventory_csv

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> int:
    base_dir = Path(__file__).resolve().parent
    raw_csv = base_dir / "data" / "raw_inventory.csv"
    cleaned_csv = base_dir / "data" / "cleaned_inventory.csv"
    output_pdf = base_dir / "data" / "printable_labels.pdf"

    logger.info("Starting Bewley Sweeper Service SKU & Barcode Label Maker...")

    try:
        # Step 1: Clean messy data and assign unique Code-128-safe SKUs
        cleaned_count, skipped_blanks = process_inventory_csv(raw_csv, cleaned_csv)

        # Step 2: Build print-ready 30-up Code 128 barcode label PDF
        labels_count, skipped_labels = generate_labels_pdf(cleaned_csv, output_pdf)

    except FileNotFoundError as err:
        logger.error("Missing file: %s", err)
        logger.error(
            "Make sure a COPY of your inventory CSV is saved at: %s", raw_csv
        )
        return 1
    except ValueError as err:
        logger.error("Data validation error: %s", err)
        return 1
    except Exception as err:
        logger.error("Unexpected error during processing: %s", err)
        return 1

    logger.info("------------------------------------------------------------")
    logger.info("ALL DONE!")
    logger.info("  Source file (untouched):  %s", raw_csv)
    logger.info("  Master SKU lookup CSV:    %s (%d items, %d blank skipped)", cleaned_csv, cleaned_count, skipped_blanks)
    logger.info("  Printable barcode PDF:    %s (%d labels, %d skipped)", output_pdf, labels_count, skipped_labels)
    logger.info("  Print tip: Choose 'Actual Size' / '100%' (do NOT scale to fit).")
    logger.info("------------------------------------------------------------")
    return 0


if __name__ == "__main__":
    sys.exit(main())
