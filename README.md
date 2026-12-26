# bewley-sku-barcode-tool

A standalone Python tool that turns a messy inventory spreadsheet copy into:
1. A clean master cross-reference spreadsheet (`data/cleaned_inventory.csv`) pairing each old ID with a new, human-readable SKU.
2. A print-ready PDF of Code 128 barcode labels (`data/printable_labels.pdf`) formatted for standard 30-up US Letter sticker sheets (Avery 5160) that scan with standard USB barcode scanners and phone camera apps.

Safety Rule: This tool never edits, overwrites, or deletes your original input spreadsheet. Always place a copy of your exported inventory CSV inside the `data/` folder.

---

## Folder Structure

```text
├── main.py                      # One-command runner (runs Step 1 + Step 2)
├── requirements.txt             # Pinned external libraries
├── README.md                    # This guide
├── data/
│   ├── raw_inventory.csv        # Input: READ-ONLY copy of your inventory CSV
│   ├── cleaned_inventory.csv    # Output: Master SKU lookup table
│   └── printable_labels.pdf     # Output: Ready-to-print 30-up barcode sheet
├── src/
│   ├── sku_generator.py         # Step 1: Cleans data & assigns unique SKUs
│   └── label_generator.py       # Step 2: Builds vector Code 128 label PDF
└── tests/
    ├── test_sku_generator.py    # Automated checks for Step 1
    └── test_label_generator.py  # Automated checks for Step 2
