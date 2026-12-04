from pathlib import Path

from exercise_formatter.extraction.txt_extractor import extract_txt

FIXTURES = Path(__file__).parent.parent / "fixtures" / "txt"


def test_extract_txt_reads_file_content():
    document = extract_txt(FIXTURES / "numbered_dot.txt")
    assert "Qual é a capital do Brasil?" in document.text


def test_extract_txt_records_source_path():
    document = extract_txt(FIXTURES / "numbered_dot.txt")
    assert document.source_path.endswith("numbered_dot.txt")


def test_extract_txt_strips_byte_order_mark():

    document = extract_txt(FIXTURES / "com_bom.txt")

    assert not document.text.startswith("﻿")
    assert document.text.startswith("1. Qual é a capital do Brasil?")


def test_extract_txt_normalizes_windows_line_endings():
    document = extract_txt(FIXTURES / "crlf_windows.txt")

    assert "\r" not in document.text
    assert document.text.startswith("1. Qual é o maior mamífero do planeta?\n")


def test_extract_txt_reads_plain_utf8_without_bom():
    document = extract_txt(FIXTURES / "numbered_paren.txt")

    assert document.text.startswith("1) Qual planeta")
