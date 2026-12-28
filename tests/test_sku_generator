"""
Automated unit tests for src/sku_generator.py.

Verifies:
- Standard category mapping (VAC, JAN, FDS, ACC)
- Fallback to GEN for missing brand or category
- Blank row skipping
- Zero duplicate SKUs even on identical rows
- Special characters stripped safely from brand codes
- Protection against overwriting the original input file
"""

import tempfile
import unittest
from pathlib import Path

from src.sku_generator import (
    generate_skus,
    normalize_brand_code,
    normalize_category,
    process_inventory_csv,
)


class TestSKUGenerator(unittest.TestCase):
    def test_category_mapping_and_fallback(self):
        self.assertEqual(normalize_category("Vacuums"), "VAC")
        self.assertEqual(normalize_category("vacuums & parts"), "VAC")
        self.assertEqual(normalize_category("Janitorial & Floor Care"), "JAN")
        self.assertEqual(normalize_category("Food Service"), "FDS")
        self.assertEqual(normalize_category("Accessories / Misc"), "ACC")
        self.assertEqual(normalize_category(""), "GEN")
        self.assertEqual(normalize_category("   "), "GEN")
        self.assertEqual(normalize_category("Unrecognized"), "GEN")

    def test_brand_code_normalization_and_symbols(self):
        self.assertEqual(normalize_brand_code("Sanitaire"), "SAN")
        self.assertEqual(normalize_brand_code("3M"), "3MX")
        self.assertEqual(normalize_brand_code("O'Reilly / Misc!"), "ORL")
        self.assertEqual(normalize_brand_code(""), "GEN")
        self.assertEqual(normalize_brand_code("!!!"), "GEN")

    def test_blank_rows_skipped_and_duplicates_prevented(self):
        sample_rows = [
            {
                "old_id": "1001",
                "brand": "Sanitaire",
                "category": "Vacuums",
                "product_name": 'SC886 / 12" Red',
                "price": "349.99",
            },
            {"old_id": "", "brand": "", "category": "", "product_name": "", "price": ""},
            {
                "old_id": "1009",
                "brand": "Sanitaire",
                "category": "Vacuums",
                "product_name": 'SC886 / 12" Red',
                "price": "349.99",
            },
            {
                "old_id": "1008",
                "brand": "   ",
                "category": "",
                "product_name": "Mystery Adapter",
                "price": "9.99",
            },
        ]

        cleaned, skipped = generate_skus(sample_rows)
        self.assertEqual(skipped, 1)
        self.assertEqual(len(cleaned), 3)

        skus = [item["new_sku"] for item in cleaned]
        # Every SKU must be unique
        self.assertEqual(len(skus), len(set(skus)))
        self.assertEqual(skus[0], "VAC-SAN-0001")
        self.assertEqual(skus[1], "VAC-SAN-0002")
        self.assertEqual(skus[2], "GEN-GEN-0001")

    def test_refuses_to_overwrite_input_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            same_file = Path(tmpdir) / "raw_inventory.csv"
            same_file.write_text("old_id,brand,category,product_name,price\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                process_inventory_csv(same_file, same_file)


if __name__ == "__main__":
    unittest.main()
