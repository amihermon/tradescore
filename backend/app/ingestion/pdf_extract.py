"""PDF/image text extraction: try text-layer extraction first (fast, exact),
fall back to OCR only when a page has no extractable text layer (i.e. it's a
scanned image)."""
import io

from pypdf import PdfReader


def extract_pdf_text(file_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(file_bytes))
    pages_text = []
    needs_ocr_pages = []
    for i, page in enumerate(reader.pages):
        text = (page.extract_text() or "").strip()
        if text:
            pages_text.append(text)
        else:
            pages_text.append("")
            needs_ocr_pages.append(i)

    if needs_ocr_pages:
        ocr_text_by_page = _ocr_pdf_pages(file_bytes, needs_ocr_pages)
        for i in needs_ocr_pages:
            pages_text[i] = ocr_text_by_page.get(i, "")

    return "\n\n".join(t for t in pages_text if t)


def _ocr_pdf_pages(file_bytes: bytes, page_indices: list[int]) -> dict[int, str]:
    """Rasterize the given pages and run Tesseract. Requires poppler
    (pdf2image) and tesseract-ocr installed in the runtime image — see
    backend/Dockerfile."""
    try:
        from pdf2image import convert_from_bytes
        import pytesseract
    except ImportError:
        return {}

    results = {}
    images = convert_from_bytes(file_bytes)
    for i in page_indices:
        if i < len(images):
            results[i] = pytesseract.image_to_string(images[i])
    return results


def extract_image_text(file_bytes: bytes) -> str:
    """OCR for standalone image attachments (JPEG/PNG scans of packing lists,
    invoices, etc.)."""
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        return ""
    return pytesseract.image_to_string(Image.open(io.BytesIO(file_bytes)))
