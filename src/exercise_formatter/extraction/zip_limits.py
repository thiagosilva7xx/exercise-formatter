from __future__ import annotations

import zipfile
from pathlib import Path
from typing import BinaryIO

MAX_ENTRIES = 10_000
MAX_ENTRY_BYTES = 512 * 1024 * 1024
MAX_TOTAL_BYTES = 1024 * 1024 * 1024
MAX_COMPRESSION_RATIO = 100
RATIO_MIN_BYTES = 1024 * 1024

_MIB = 1024 * 1024


class UnsafeZipError(Exception):
    """O ZIP passa dos limites: a mensagem é para o usuário, em português."""


def check_zip(source: str | Path | BinaryIO) -> None:
    try:
        with zipfile.ZipFile(source) as archive:
            entries = archive.infolist()
    except (zipfile.BadZipFile, OSError, ValueError):
        return
    if len(entries) > MAX_ENTRIES:
        raise UnsafeZipError(
            f"o arquivo tem {len(entries)} entradas (o limite é {MAX_ENTRIES}) e não parece um documento "
            "do Word de verdade"
        )
    total = 0
    for entry in entries:
        total += entry.file_size
        if entry.file_size > MAX_ENTRY_BYTES:
            raise UnsafeZipError(
                f"uma parte do arquivo ({entry.filename}) ocuparia {entry.file_size // _MIB} MB descompactada "
                f"(o limite é {MAX_ENTRY_BYTES // _MIB} MB)"
            )
        if (
            entry.file_size >= RATIO_MIN_BYTES
            and entry.file_size > MAX_COMPRESSION_RATIO * max(entry.compress_size, 1)
        ):
            raise UnsafeZipError(
                f"a taxa de compactação de uma parte do arquivo ({entry.filename}) é suspeita: "
                f"{entry.compress_size // 1024 + 1} KB viraria {entry.file_size // _MIB} MB — pode ser um arquivo "
                "feito para esgotar a memória"
            )
    if total > MAX_TOTAL_BYTES:
        raise UnsafeZipError(
            f"o arquivo ocuparia {total // _MIB} MB descompactado, no total (o limite é {MAX_TOTAL_BYTES // _MIB} MB)"
        )
