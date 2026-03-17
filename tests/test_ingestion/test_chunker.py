from src.ingestion.chunker import Chunker
from src.ingestion.pdf_parser import PageContent, TableData
from src.models.enums import ChunkType


class TestChunker:
    def test_text_only_pages(self):
        pages = [
            PageContent(page_number=1, text="First page text."),
            PageContent(page_number=2, text="Second page text."),
        ]
        chunker = Chunker()
        chunks = chunker.chunk_document(pages, tables={})

        assert len(chunks) == 2
        assert chunks[0].chunk_type == ChunkType.TEXT
        assert chunks[0].page_number == 1
        assert chunks[0].chunk_index == 0
        assert chunks[0].char_start == 0
        assert chunks[0].char_end == len("First page text.")
        assert chunks[1].char_start == len("First page text.")

    def test_page_with_table(self):
        pages = [PageContent(page_number=1, text="Some text before table.")]
        tables = {
            1: [
                TableData(
                    page_number=1,
                    table_index=0,
                    headers=["Name", "Value"],
                    rows=[["Fee Rate", "2.9%"], ["Volume", "$1M"]],
                )
            ]
        }
        chunker = Chunker()
        chunks = chunker.chunk_document(pages, tables)

        assert len(chunks) == 2
        assert chunks[0].chunk_type == ChunkType.TEXT
        assert chunks[1].chunk_type == ChunkType.TABLE
        assert chunks[1].table_json is not None
        assert chunks[1].table_json["headers"] == ["Name", "Value"]
        assert len(chunks[1].table_json["rows"]) == 2

    def test_empty_page_skipped(self):
        pages = [
            PageContent(page_number=1, text="   "),
            PageContent(page_number=2, text="Has content"),
        ]
        chunker = Chunker()
        chunks = chunker.chunk_document(pages, tables={})

        assert len(chunks) == 1
        assert chunks[0].page_number == 2

    def test_cumulative_offsets(self):
        pages = [
            PageContent(page_number=1, text="AAAA"),
            PageContent(page_number=2, text="BBBB"),
        ]
        chunker = Chunker()
        chunks = chunker.chunk_document(pages, tables={})

        assert chunks[0].char_start == 0
        assert chunks[0].char_end == 4
        assert chunks[1].char_start == 4
        assert chunks[1].char_end == 8

    def test_flatten_table(self):
        table = TableData(
            page_number=1,
            table_index=0,
            headers=["A", "B"],
            rows=[["1", "2"]],
        )
        text = Chunker._flatten_table(table)
        assert "A | B" in text
        assert "1 | 2" in text
