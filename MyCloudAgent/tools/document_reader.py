
from pathlib import Path


def read_txt(file_path):
    """Extract text from a TXT file (with UTF-8 BOM and fallback handling)."""
    path = Path(file_path)
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return path.read_text(encoding="cp1252", errors="replace")


def read_pdf(file_path):
    """Extract text from a PDF file."""
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ImportError("pypdf is required to read PDF files: pip install pypdf") from exc

    reader = PdfReader(str(file_path))

    pages = []

    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""

        pages.append(
            f"\n--- Page {page_number} ---\n{text}"
        )

    return "\n".join(pages)


def read_docx(file_path):
    """Extract text from a Word document."""
    try:
        from docx import Document
    except ImportError as exc:
        raise ImportError("python-docx is required to read DOCX files: pip install python-docx") from exc

    document = Document(str(file_path))

    paragraphs = [
        paragraph.text
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    ]

    return "\n".join(paragraphs)


def extract_text(file_path):
    """Read a supported document."""

    path = Path(file_path)

    if not path.exists() or not path.is_file():
        raise FileNotFoundError("Document not found.")

    extension = path.suffix.lower()

    if extension == ".txt":
        return read_txt(path)

    elif extension == ".pdf":
        return read_pdf(path)

    elif extension == ".docx":
        return read_docx(path)

    else:
        raise ValueError("Unsupported document format.")

