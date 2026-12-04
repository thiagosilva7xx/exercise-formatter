from __future__ import annotations

import os
from pathlib import Path


def same_file(first: str | Path, second: str | Path) -> bool:
    first, second = Path(first), Path(second)
    try:
        if first.exists() and second.exists():
            return os.path.samefile(first, second)
    except OSError:
        pass
    return os.path.normcase(os.path.abspath(first)) == os.path.normcase(os.path.abspath(second))
