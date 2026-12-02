---
name: ocr
command: /ocr
description: Extract and clean text from screenshots, scanned PDFs, and images using OCR or Vision models.
triggers: ["/ocr", "ocr", "extract text from image", "scanned pdf"]
---

# OCR & Document Extraction Skill

## Instructions
1. Identify the input source (`.png`, `.jpg`, `.webp`, or scanned `.pdf`).
2. Prefer local OCR (`pytesseract` + `pillow`, or `rapidocr`) for offline privacy; escalate to a Vision-capable API (Gemini / Claude) only in `hybrid` or `online` mode when handwriting or complex tables fail local OCR.
3. Clean OCR artifacts (broken line wraps, stray symbols) and present both raw extracted text and structured summary.
