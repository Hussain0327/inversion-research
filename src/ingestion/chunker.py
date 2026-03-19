"""Document chunking for parsed PDF pages and tables."""

from dataclasses import dataclass

from src.ingestion.pdf_parser import PageContent, TableData
from src.models.enums import ChunkType


@dataclass
class ChunkData:
    page_number: int
    chunk_index: int
    chunk_text: str
    chunk_type: ChunkType
    char_start: int
    char_end: int
    table_json: dict | None = None


class Chunker:
    """Segments parsed PDF pages and tables into typed chunks."""

    def chunk_document(
        self,
        pages: list[PageContent],
        tables: dict[int, list[TableData]],
    ) -> list[ChunkData]:
        chunks: list[ChunkData] = []
        cumulative_offset = 0

        for page in pages:
            page_num = page.page_number
            page_chunk_index = 0

            # Text chunk for the page
            text = page.text.strip()
            if text:
                chunk = ChunkData(
                    page_number=page_num,
                    chunk_index=page_chunk_index,
                    chunk_text=text,
                    chunk_type=ChunkType.TEXT,
                    char_start=cumulative_offset,
                    char_end=cumulative_offset + len(text),
                )
                chunks.append(chunk)
                cumulative_offset += len(text)
                page_chunk_index += 1

            # Table chunks for the page
            page_tables = tables.get(page_num, [])
            for table_data in page_tables:
                table_text = self._flatten_table(table_data)
                if not table_text:
                    continue

                table_json = {
                    "headers": table_data.headers,
                    "rows": table_data.rows,
                }
                chunk = ChunkData(
                    page_number=page_num,
                    chunk_index=page_chunk_index,
                    chunk_text=table_text,
                    chunk_type=ChunkType.TABLE,
                    char_start=cumulative_offset,
                    char_end=cumulative_offset + len(table_text),
                    table_json=table_json,
                )
                chunks.append(chunk)
                cumulative_offset += len(table_text)
                page_chunk_index += 1

        return chunks

    @staticmethod
    def _flatten_table(table: TableData) -> str:
        """Flatten a table into readable text."""
        lines = []
        if table.headers:
            lines.append(" | ".join(table.headers))
            lines.append("-" * len(lines[0]))
        for row in table.rows:
            lines.append(" | ".join(row))
        return "\n".join(lines)
