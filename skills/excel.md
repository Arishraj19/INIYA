---
name: excel
command: /excel
description: Read, analyze, and generate Excel (.xlsx) and CSV workbooks with structured sheets and formulas.
triggers: ["/excel", "/xlsx", ".xlsx", "spreadsheet", "excel"]
---

# Excel & Tabular Data Skill

## Instructions
1. Inspect sheet names, column headers, and row counts first before transforming data.
2. Use `openpyxl` (or `csv` stdlib fallback) to create clean workbooks with header styling, explicit column widths, and native Excel formulas (`=SUM(...)`, `=AVERAGE(...)`) rather than hardcoded totals where appropriate.
3. Validate that numeric types remain numbers (not strings) and verify saved `.xlsx` files reopen cleanly.
