"""
Data loading helpers for Phase 2 dataset inspection.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Generator, Optional
from xml.etree import ElementTree
from zipfile import ZipFile

try:
    import orjson as _json
except ImportError:  # pragma: no cover - optional optimization
    import json as _json

logger = logging.getLogger(__name__)

WORD_NAMESPACE = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


@dataclass
class JSONLStreamStats:
    total_lines: int = 0
    yielded_records: int = 0
    skipped_blank_lines: int = 0
    skipped_malformed_lines: int = 0


def load_job_description(file_path: str) -> str:
    """
    Extract text from a DOCX file using only the Python standard library.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Job description file not found: {path}")

    paragraphs = []
    with ZipFile(path) as archive:
        document_xml = archive.read("word/document.xml")

    root = ElementTree.fromstring(document_xml)
    for paragraph in root.findall(".//w:p", WORD_NAMESPACE):
        text_nodes = [node.text for node in paragraph.findall(".//w:t", WORD_NAMESPACE) if node.text]
        line = "".join(text_nodes).strip()
        if line:
            paragraphs.append(line)

    return "\n".join(paragraphs)


def load_candidates_generator(
    file_path: str,
    stats: Optional[JSONLStreamStats] = None,
) -> Generator[Dict[str, Any], None, None]:
    """
    Stream candidate records from a JSONL file without loading the full dataset.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Candidate dataset file not found: {path}")

    stream_stats = stats if stats is not None else JSONLStreamStats()

    with path.open("r", encoding="utf-8") as handle:
        for line_number, raw_line in enumerate(handle, start=1):
            stream_stats.total_lines += 1

            if not raw_line.strip():
                stream_stats.skipped_blank_lines += 1
                continue

            try:
                record = _json.loads(raw_line)
            except json.JSONDecodeError as exc:
                stream_stats.skipped_malformed_lines += 1
                logger.warning("Skipping malformed JSON on line %s: %s", line_number, exc)
                continue

            if not isinstance(record, dict):
                stream_stats.skipped_malformed_lines += 1
                logger.warning("Skipping non-object JSON record on line %s", line_number)
                continue

            stream_stats.yielded_records += 1
            yield record
