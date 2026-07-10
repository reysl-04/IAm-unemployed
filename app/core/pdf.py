from io import BytesIO

from pypdf import PdfReader


class PDFParseError(Exception):
    pass


def extract_text(data: bytes) -> str:
    try:
        reader = PdfReader(BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()
    except Exception as exc:  # noqa: BLE001
        raise PDFParseError(f"Failed to parse PDF: {exc}") from exc
