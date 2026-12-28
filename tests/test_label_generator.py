"""
Automated unit tests for src/label_generator.py.

Verifies:
- Long product names truncate cleanly without crashing
- Price formatting handles missing, numeric, and non-numeric values
- Rows missing new_sku are skipped safely
- Multi-page PDF output is actually created and non-empty (>30 items)
"""

import csv
import tempfile
import unittest
from pathlib import Path

from src.label_generator import (
    format_price,
    generate_labels_pdf,
    load_cleaned_items,
    truncate_text,
)


class TestLabelGenerator(unittest.TestCase):
    def test_truncate_text(self):
        short_name = "SC886 Upright"
        self.assertEqual(truncate_text(short_name), short_name)

        long_name = "Super Extra Heavy Duty Commercial Upright Vacuum Cleaner Model X900"
        truncated = truncate_text(long_name, max_chars=30)
        self.assertEqual(len(truncated), 30)
        self.assertTrue(truncated.endswith("..."))

    def test_format_price(self):
        self.assertEqual(format_price("14.95"), "$14.95")
        self.assertEqual(format_price("$299"), "$299.00")
        self.assertEqual(format_price(""), "")
        self.assertEqual(format_price("   "), "")
        self.assertEqual(format_price("CALL"), "CALL")

    def test_skips_missing_sku_and_generates_multipage_pdf(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            csv_path = tmp_path / "cleaned_inventory.csv"
            pdf_path = tmp_path / "printable_labels.pdf"

            # Create 32 valid rows (forces 2 PDF pages) + 1 invalid row without SKU
            with csv_path.open(mode="w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(
                    f, fieldnames=["new_sku", "product_name", "price"]
                )
                writer.writeheader()
                for i in range(1, 33):
                    writer.writerow(
                        {
                            "new_sku": f"VAC-SAN-{i:04d}",
                            "product_name": f"Test Vacuum Part #{i} / Heavy Duty",
                            "price": "19.99",
                        }
                    )
                writer.writerow(
                    {
                        "new_sku": "",
                        "product_name": "Broken Row No SKU",
                        "price": "5.00",
                    }
                )

            items, skipped = load_cleaned_items(csv_path)
            self.assertEqual(len(items), 32)
            self.assertEqual(skipped, 1)

            labels_written, pdf_skipped = generate_labels_pdf(csv_path, pdf_path)
            self.assertEqual(labels_written, 32)
            self.assertEqual(pdf_skipped, 1)
            self.assertTrue(pdf_path.exists())
            self.assertGreater(pdf_path.stat().st_size, 1000)


if __name__ == "__main__":
    unittest.main()
