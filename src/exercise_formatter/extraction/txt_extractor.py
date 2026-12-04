from __future__ import annotations

from pathlib import Path

from exercise_formatter.domain.models import RawDocument


def extract_txt(path: str | Path, encoding: str = "utf-8-sig") -> RawDocument:
    path = Path(path)
    text = path.read_text(encoding=encoding)
    return RawDocument(source_path=str(path), text=text)
