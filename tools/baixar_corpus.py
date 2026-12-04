"""Baixa o corpus público (``tools/corpus_publico.csv``) para ``C:\\TCC\\corpus\\publico\\`` (fora do repositório).

Uso: ``python tools/baixar_corpus.py [--destino PASTA] [--verificar]``

Cada linha do CSV (``url, nome, fonte, nota``) vira um arquivo ``<nome>`` na pasta. O que já está lá com o mesmo SHA-256 do
manifesto não é baixado de novo. Só vale PDF: uma resposta que não começa por ``%PDF`` é recusada. ``--verificar`` só confere,
sem baixar, que cada URL responde (HEAD) com ``application/pdf``. O ``manifest.json`` da pasta guarda url, nome, fonte, tamanho e
SHA-256 de cada arquivo (ordenado, sem data). Os PDFs nunca entram no repositório (``corpus/`` está no ``.gitignore``).
"""

from __future__ import annotations

import os

import argparse
import csv
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

CSV_PATH = Path(__file__).with_name("corpus_publico.csv")
DEFAULT_DEST = Path(os.path.join(os.environ.get("PROVARQ_DADOS", "dados"), "corpus", "publico"))
HEADERS = {"User-Agent": "exercise-formatter-corpus/1.0 (pesquisa; TCC)"}


def rows() -> list[dict]:
    with open(CSV_PATH, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def check(url: str) -> str:
    request = urllib.request.Request(url, method="HEAD", headers=HEADERS)
    with urllib.request.urlopen(request, timeout=60) as response:
        return f"{response.status} {response.headers.get('Content-Type', '')}"


def download(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=180) as response:
        data = response.read()
    if not data.startswith(b"%PDF"):
        raise ValueError("a resposta não é um PDF")
    return data


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--destino", default=str(DEFAULT_DEST))
    parser.add_argument("--verificar", action="store_true")
    args = parser.parse_args(argv)
    destination = Path(args.destino)
    failures = 0
    manifest_path = destination / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    for row in rows():
        name, url = row["nome"], row["url"]
        try:
            if args.verificar:
                print(f"{check(url)}  {name}")
                continue
            destination.mkdir(parents=True, exist_ok=True)
            target = destination / name
            known = manifest.get(name, {}).get("sha256")
            if target.exists() and known and hashlib.sha256(target.read_bytes()).hexdigest() == known:
                print(f"já existe  {name}")
                continue
            data = download(url)
            target.write_bytes(data)
            manifest[name] = {"url": url, "fonte": row["fonte"], "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            print(f"baixado    {name} ({len(data)} bytes)")
        except Exception as error:  # noqa: BLE001
            failures += 1
            print(f"FALHOU     {name}: {type(error).__name__}: {error}", file=sys.stderr)
    if not args.verificar and manifest:
        manifest_path.write_text(json.dumps(dict(sorted(manifest.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
