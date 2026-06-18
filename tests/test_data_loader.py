from pathlib import Path
from zipfile import ZipFile

import pytest

from src.data_loader import JSONLStreamStats, load_candidates_generator, load_job_description


def write_minimal_docx(path: Path, paragraphs: list[str]) -> None:
    document_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    {paragraphs_xml}
  </w:body>
</w:document>
"""
    paragraphs_xml = "".join(
        f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>" for text in paragraphs
    )
    with ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", "")
        archive.writestr("word/document.xml", document_xml.format(paragraphs_xml=paragraphs_xml))


def test_load_job_description_reads_docx_text(tmp_path: Path) -> None:
    docx_path = tmp_path / "job_description.docx"
    write_minimal_docx(docx_path, ["Senior AI Engineer", "Hybrid role in Pune"])

    result = load_job_description(str(docx_path))

    assert "Senior AI Engineer" in result
    assert "Hybrid role in Pune" in result


def test_load_job_description_raises_for_missing_file() -> None:
    with pytest.raises(FileNotFoundError):
        load_job_description("does-not-exist.docx")


def test_load_candidates_generator_streams_and_skips_malformed_lines(tmp_path: Path) -> None:
    dataset_path = tmp_path / "candidates.jsonl"
    dataset_path.write_text(
        (
            "\n".join(
                [
                    '{"candidate_id": "CAND_0000001", "profile": {}}',
                    '{"candidate_id": "CAND_0000002", "profile": {}}',
                    '{"candidate_id": "broken"',
                    '["not", "an", "object"]',
                ]
            )
            + "\n\n"
        ),
        encoding="utf-8",
    )
    stats = JSONLStreamStats()

    records = list(load_candidates_generator(str(dataset_path), stats=stats))

    assert [record["candidate_id"] for record in records] == ["CAND_0000001", "CAND_0000002"]
    assert stats.yielded_records == 2
    assert stats.skipped_malformed_lines == 2
    assert stats.skipped_blank_lines == 1
    assert stats.total_lines == 5


def test_load_candidates_generator_raises_for_missing_file() -> None:
    with pytest.raises(FileNotFoundError):
        list(load_candidates_generator("missing.jsonl"))
