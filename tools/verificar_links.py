"""Confere os links relativos dos arquivos Markdown rastreados pelo git: o arquivo de destino (ou a pasta) tem de existir.

Uso: python tools/verificar_links.py [--ancoras]   (sai com 1 se houver link quebrado; com --ancoras confere também o #titulo dentro do arquivo de destino)
Ignora links http(s), mailto e os que ficam dentro de blocos de código e de `trechos`."""

from __future__ import annotations

import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$", re.MULTILINE)


def tracked_markdown() -> list[Path]:
    out = subprocess.run(["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout.split("\n")
    return [ROOT / line for line in out if line]


def strip_code(text: str) -> str:
    text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    return re.sub(r"`[^`\n]*`", "", text)


def slug(title: str) -> str:
    text = unicodedata.normalize("NFKD", title.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^\w\s-]", "", text).strip()
    return re.sub(r"\s", "-", text)


def anchors(path: Path) -> set[str]:
    return {slug(match.group(1)) for match in HEADING.finditer(path.read_text(encoding="utf-8"))}


def main() -> int:
    check_anchors = "--ancoras" in sys.argv
    broken = 0
    for path in tracked_markdown():
        for target in LINK.findall(strip_code(path.read_text(encoding="utf-8"))):
            if re.match(r"(?:https?:|mailto:)", target):
                continue
            file_part, _, anchor = target.partition("#")
            destination = path if not file_part else (path.parent / file_part).resolve()
            if not destination.exists():
                print(f"{path.relative_to(ROOT)}: {target}: destino não existe")
                broken += 1
            elif check_anchors and anchor and destination.suffix == ".md" and slug(anchor) not in anchors(destination):
                print(f"{path.relative_to(ROOT)}: {target}: âncora não existe")
                broken += 1
    print(f"links quebrados: {broken}")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
