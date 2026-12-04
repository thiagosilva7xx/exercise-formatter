"""Auditoria de publicação: o que iria a público se o histórico COMPLETO (todos os ramos e tags) fosse enviado a um repositório novo. **Só lê**: não reescreve nada, não publica nada.

Uso: ``python tools/auditar_publicacao.py [--saida auditoria.json]``. Percorre ``git rev-list --objects --all`` e lê cada blob uma vez (``git cat-file --batch``), e junta:
blobs grandes (acima de 5 MB) e arquivos binários por extensão (.pdf, .docx, .pptx, .gguf, .zip, .exe, .png...), com o primeiro commit e os ramos de origem; a classificação por pasta (próprio, sintético, domínio público,
terceiros); o que parece dado pessoal (e-mails, caminhos com o nome de usuário do Windows) e segredo (tokens, chaves); e os autores dos commits. O texto da auditoria vem dos números daqui.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
BIG = 5 * 1024 * 1024
BINARY_EXTENSIONS = {".pdf", ".docx", ".pptx", ".xlsx", ".gguf", ".zip", ".exe", ".dll", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".json", ".bin", ".whl", ".tar", ".gz", ".7z"}
PATTERNS = {
    "email": re.compile(rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"),
    "caminho_windows_usuario": re.compile(rb"[A-Za-z]:\\+Users\\+([A-Za-z0-9_. -]+?)(?=[\\\"'\s])"),
    "token_github": re.compile(rb"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"),
    "chave_aws": re.compile(rb"AKIA[0-9A-Z]{16}"),
    "chave_privada": re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "token_slack": re.compile(rb"xox[baprs]-[A-Za-z0-9-]{10,}"),
    "chave_api_estilo_sk": re.compile(rb"\bsk-[A-Za-z0-9]{20,}"),
    "atribuicao_segredo": re.compile(rb"(?i)\b(?:password|passwd|secret|api[_-]?key|access[_-]?token)\b\s*[=:]\s*['\"][^'\"\s]{6,}['\"]"),
}


def git(*args: str, input_: bytes | None = None) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, input=input_, capture_output=True, check=True).stdout


def objects() -> dict[str, str]:

    out = {}
    for line in git("rev-list", "--objects", "--all").decode("utf-8", "replace").splitlines():
        sha, _, path = line.partition(" ")
        out.setdefault(sha, path)
    return out


def sizes(shas: list[str]) -> dict[str, tuple[str, int]]:
    data = git("cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)", input_="\n".join(shas).encode()).decode().splitlines()
    return {parts[0]: (parts[1], int(parts[2])) for parts in (line.split() for line in data)}


def origin(path: str) -> dict:

    log = git("log", "--all", "--diff-filter=A", "--format=%h %ad %s", "--date=short", "--", path).decode("utf-8", "replace").splitlines()
    commit = log[-1] if log else ""
    branches = []
    if commit:
        branches = [b.strip(" *") for b in git("branch", "-a", "--contains", commit.split()[0]).decode().splitlines()]
    return {"primeiro_commit": commit, "ramos": branches}


def classify(path: str) -> str:
    low = path.replace("\\", "/").lower()
    if "propria" in low or low.startswith("pdfs_validacao/propria"):
        return "proprio"
    if any(k in low for k in ("sintetic", "synthetic", "/generated", "fixtures/")):
        return "sintetico_ou_fixture"
    if any(k in low for k in ("inep", "enem", "publico")):
        return "dominio_publico"
    if any(k in low for k in ("sas", "sistematica", "livro", "apostila", "isomeria", "euclidiana", "geometria", "matematica basica", "c5e", "c6e", "aquecimento", "edital", "simulado", "mhs")):
        return "terceiros_possivel"
    return "outro"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--saida", default="")
    args = parser.parse_args(argv)
    objs = objects()
    info = sizes(list(objs))
    blobs = {sha: (objs[sha], info[sha][1]) for sha in objs if info.get(sha, ("", 0))[0] == "blob"}
    result: dict = {"blobs": len(blobs), "tamanho_total_mb": round(sum(s for _, s in blobs.values()) / 1e6, 2)}

    result["grandes"] = sorted(({"path": p, "mb": round(s / 1e6, 2)} for p, s in blobs.values() if s > BIG), key=lambda x: -x["mb"])
    by_ext: dict = defaultdict(lambda: {"arquivos": 0, "bytes": 0, "maiores": []})
    for path, size in blobs.values():
        ext = Path(path).suffix.lower()
        if ext in BINARY_EXTENSIONS:
            by_ext[ext]["arquivos"] += 1
            by_ext[ext]["bytes"] += size
            by_ext[ext]["maiores"].append((size, path))
    result["por_extensao"] = {e: {"arquivos": v["arquivos"], "mb": round(v["bytes"] / 1e6, 2), "maiores": [{"path": p, "kb": round(s / 1e3, 1)} for s, p in sorted(v["maiores"], reverse=True)[:5]]} for e, v in sorted(by_ext.items())}

    docs = [(p, s) for p, s in blobs.values() if Path(p).suffix.lower() in {".pdf", ".docx", ".pptx", ".gguf", ".zip", ".exe"}]
    seen, classified = set(), defaultdict(list)
    for path, size in docs:
        if path not in seen:
            seen.add(path)
            classified[classify(path)].append({"path": path, "kb": round(size / 1e3, 1)})
    result["classificacao_binarios"] = {k: v for k, v in classified.items()}

    hits: dict = {name: Counter() for name in PATTERNS}
    where: dict = {name: defaultdict(set) for name in PATTERNS}
    text_blobs = [sha for sha, (path, size) in blobs.items() if size < 3_000_000 and Path(path).suffix.lower() not in {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".docx", ".pptx", ".gguf", ".zip", ".exe", ".dll", ".whl"}]
    process = subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for sha in text_blobs:
        process.stdin.write(sha.encode() + b"\n")
        process.stdin.flush()
        header = process.stdout.readline().split()
        size = int(header[2])
        content = process.stdout.read(size)
        process.stdout.read(1)
        for name, pattern in PATTERNS.items():
            for match in pattern.finditer(content):
                value = (match.group(1) if name == "caminho_windows_usuario" else match.group(0)).decode("utf-8", "replace")
                hits[name][value] += 1
                where[name][value].add(blobs[sha][0])
    process.stdin.close()
    process.wait()
    result["varredura"] = {name: [{"valor": v, "ocorrencias": n, "arquivos": sorted(where[name][v])[:4]} for v, n in c.most_common(25)] for name, c in hits.items() if c}
    result["autores"] = sorted(set(git("log", "--all", "--format=%an <%ae>").decode("utf-8", "replace").splitlines()))
    result["commits"] = len(git("rev-list", "--all").decode().split())
    for item in result["grandes"][:10]:
        item.update(origin(item["path"]))
    print(json.dumps(result, ensure_ascii=False, indent=1))
    if args.saida:
        Path(args.saida).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
