import fitz

from src.ingestion.pdf_parser import PdfParser


def _create_test_pdf(pages: list[str]) -> bytes:
    """Create a synthetic PDF with the given page texts."""
    doc = fitz.open()
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=12)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


class TestPdfParser:
    def test_parse_with_pymupdf_single_page(self):
        parser = PdfParser()
        pdf_bytes = _create_test_pdf(["Hello, World!"])
        pages = parser.parse_with_pymupdf(pdf_bytes)
        assert len(pages) == 1
        assert pages[0].page_number == 1
        assert "Hello, World!" in pages[0].text

    def test_parse_with_pymupdf_multi_page(self):
        parser = PdfParser()
        pdf_bytes = _create_test_pdf(["Page one content", "Page two content"])
        pages = parser.parse_with_pymupdf(pdf_bytes)
        assert len(pages) == 2
        assert pages[0].page_number == 1
        assert "Page one" in pages[0].text
        assert pages[1].page_number == 2
        assert "Page two" in pages[1].text

    def test_parse_empty_pdf(self):
        parser = PdfParser()
        doc = fitz.open()
        doc.new_page()
        pdf_bytes = doc.tobytes()
        doc.close()
        pages = parser.parse_with_pymupdf(pdf_bytes)
        assert len(pages) == 1
        # Empty page has empty or whitespace-only text
        assert pages[0].text.strip() == ""

    def test_extract_tables_no_tables(self):
        parser = PdfParser()
        pdf_bytes = _create_test_pdf(["Just plain text, no tables here."])
        tables = parser.extract_tables_pdfplumber(pdf_bytes)
        assert tables == {}
