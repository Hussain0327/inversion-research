"""PDF text and table extraction using PyMuPDF and pdfplumber."""

from dataclasses import dataclass

import fitz
import pdfplumber

from src.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class PageContent:
    page_number: int
    text: str


@dataclass
class TableData:
    page_number: int
    table_index: int
    headers: list[str]
    rows: list[list[str]]


class PdfParser:
    """Extracts text and tables from PDF bytes."""

    def parse_with_pymupdf(self, pdf_bytes: bytes) -> list[PageContent]:
        """Extracts text per page using PyMuPDF.

        Args:
            pdf_bytes: Raw PDF file contents.

        Returns:
            A list of PageContent objects, one per page.
        """
        pages: list[PageContent] = []
        try:
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        except Exception as exc:
            raise ValueError(f"Failed to open PDF with PyMuPDF: {exc}") from exc
        try:
            for page_num in range(len(doc)):
                page = doc[page_num]
                text = page.get_text("text")
                pages.append(PageContent(page_number=page_num + 1, text=text))
        finally:
            doc.close()
        logger.info("Parsed PDF with PyMuPDF", page_count=len(pages))
        return pages

    def extract_tables_pdfplumber(self, pdf_bytes: bytes) -> dict[int, list[TableData]]:
        """Extracts tables per page using pdfplumber.

        Args:
            pdf_bytes: Raw PDF file contents.

        Returns:
            A dict mapping page numbers to lists of TableData objects.
        """
        tables_by_page: dict[int, list[TableData]] = {}
        import io

        try:
            pdf_file = pdfplumber.open(io.BytesIO(pdf_bytes))
        except Exception as exc:
            raise ValueError(f"Failed to open PDF with pdfplumber: {exc}") from exc
        with pdf_file as pdf:
            for page_num, page in enumerate(pdf.pages, start=1):
                raw_tables = page.extract_tables()
                if not raw_tables:
                    continue
                page_tables: list[TableData] = []
                for table_idx, table in enumerate(raw_tables):
                    if not table or len(table) < 2:
                        continue
                    headers = [str(cell or "") for cell in table[0]]
                    rows = [[str(cell or "") for cell in row] for row in table[1:]]
                    page_tables.append(
                        TableData(
                            page_number=page_num,
                            table_index=table_idx,
                            headers=headers,
                            rows=rows,
                        )
                    )
                if page_tables:
                    tables_by_page[page_num] = page_tables

        logger.info(
            "Extracted tables with pdfplumber",
            pages_with_tables=len(tables_by_page),
        )
        return tables_by_page
