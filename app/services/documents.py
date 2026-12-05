import csv
import io
from pathlib import Path
from pypdf import PdfReader
from docx import Document as DocxDocument

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".csv", ".md"}

def extract_text_from_bytes(filename: str, content: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file format '{ext}'. Allowed: {', '.join(ALLOWED_EXTENSIONS)}")

    if ext in {".txt", ".md"}:
        return content.decode("utf-8-sig", errors="replace").strip()

    if ext == ".csv":
        text_stream = io.StringIO(content.decode("utf-8-sig", errors="replace"))
        reader = csv.reader(text_stream)
        rows = [" | ".join(row) for row in reader]
        return "\n".join(rows).strip()

    if ext == ".pdf":
        reader = PdfReader(io.BytesIO(content))
        pages = []
        for idx, page in enumerate(reader.pages, start=1):
            extracted = page.extract_text() or ""
            if extracted.strip():
                pages.append(f"[Page {idx}]\n{extracted.strip()}")
        return "\n\n".join(pages).strip()

    if ext == ".docx":
        doc = DocxDocument(io.BytesIO(content))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        sections = paragraphs
        for table in doc.tables:
            rows = [" | ".join(cell.text.strip() for cell in row.cells) for row in table.rows]
            sections.append("\n".join(rows))
        return "\n\n".join(sections).strip()

    return ""
