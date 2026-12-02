"""Office (DOCX, Excel, PPTX) and OCR capability helpers."""

import csv
import importlib.util
import shutil
from pathlib import Path
from typing import Any


def get_office_ocr_capabilities() -> dict[str, Any]:
    """Report which DOCX, Excel, PPTX, and OCR libraries are installed."""
    def _has(mod: str) -> bool:
        return importlib.util.find_spec(mod) is not None

    return {
        "docx": {"installed": _has("docx"), "install": "pip install python-docx"},
        "excel": {"installed": _has("openpyxl"), "install": "pip install openpyxl"},
        "pptx": {"installed": _has("pptx"), "install": "pip install python-pptx"},
        "ocr": {
            "installed": _has("pytesseract") and _has("PIL") and bool(shutil.which("tesseract")),
            "python_libs": _has("pytesseract") and _has("PIL"),
            "tesseract_bin": bool(shutil.which("tesseract")),
            "install": "pip install pytesseract pillow",
        },
    }


def read_spreadsheet_preview(file_path: str | Path, max_rows: int = 20) -> dict[str, Any]:
    """Read CSV natively or XLSX via openpyxl when installed."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Spreadsheet not found: {path}")

    ext = path.suffix.lower()
    if ext == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            rows = [row for _, row in zip(range(max_rows), csv.reader(handle))]
        return {"format": "csv", "sheets": {"default": rows}}

    if ext in (".xlsx", ".xlsm"):
        try:
            import openpyxl  # type: ignore
        except ImportError as exc:
            raise ImportError("openpyxl is required for .xlsx files: pip install openpyxl") from exc
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        sheets: dict[str, list[list[Any]]] = {}
        for name in wb.sheetnames[:5]:
            ws = wb[name]
            sheets[name] = [list(r) for _, r in zip(range(max_rows), ws.iter_rows(values_only=True))]
        wb.close()
        return {"format": "xlsx", "sheets": sheets}

    raise ValueError(f"Unsupported spreadsheet extension: {ext}")
