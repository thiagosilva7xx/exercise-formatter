"""Gera o esqueleto do gabarito — um JSON por documento — para o passo de
rotulagem manual. Dois modos, que nunca se misturam:"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from exercise_formatter.domain.document import ImageRun, MathRun  # noqa: E402
from exercise_formatter.extraction.docx import DocxExtractor  # noqa: E402
from exercise_formatter.extraction.txt_extractor import extract_txt  # noqa: E402
from exercise_formatter.gui_model import (  # noqa: E402
    DISPLAY_EQUATION_PLACEHOLDER,
    EQUATION_PLACEHOLDER,
    IMAGE_PLACEHOLDER,
    blocks_text,
)
from exercise_formatter.pipeline.json_export import document_to_dict  # noqa: E402
from exercise_formatter.pipeline.messages import EXPECTED_ERRORS, friendly_message  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

GABARITOS_DIR = Path(__file__).resolve().parent / "gabaritos"
GABARITOS_REAIS_DIR = Path(__file__).resolve().parent / "gabaritos_reais"

FIXTURES_TXT = sorted((ROOT / "tests" / "fixtures" / "txt").glob("*.txt"))
FIXTURES_DOCX = sorted((ROOT / "tests" / "fixtures" / "docx").glob("*.docx"))


def gabarito_path(source: Path, destino_dir: Path) -> Path:

    return destino_dir / f"{source.suffix.lstrip('.')}__{source.stem}.json"




def build_skeleton_fixtures(source: Path) -> dict:
    payload = document_to_dict(run_file(source))
    exercises = []
    for exercise in payload["exercises"]:
        exercises.append(
            {
                "identificador": exercise["identifier"],
                "enunciado": blocks_text(exercise["statement"]["blocks"]),
                "alternativas": [
                    {"rotulo": alt["label"], "texto": blocks_text(alt["blocks"])}
                    for alt in exercise["alternatives"]
                ],
            }
        )
    return {
        "fonte": str(source.relative_to(ROOT)).replace("\\", "/"),
        "formato": payload["source_format"],
        "gerado_por": "parser atual (heurísticas) — pipeline.run_file",
        "rotulado": False,
        "exercicios": exercises,
    }




def _flatten_docx_sem_parser(document) -> str:

    paragrafos = []
    for paragraph in document.paragraphs:
        pedacos = []
        for run in paragraph.runs:
            if isinstance(run, MathRun):
                pedacos.append(DISPLAY_EQUATION_PLACEHOLDER if run.is_display else EQUATION_PLACEHOLDER)
            elif isinstance(run, ImageRun):
                pedacos.append(IMAGE_PLACEHOLDER)
            else:
                pedacos.append(run.text)
        paragrafos.append("".join(pedacos))
    return "\n".join(paragrafos)


def build_skeleton_cego(source: Path) -> dict:
    suffix = source.suffix.lower()
    if suffix == ".txt":
        texto_bruto = extract_txt(source).text
        formato = "txt"
    elif suffix == ".docx":
        texto_bruto = _flatten_docx_sem_parser(DocxExtractor(source).extract())
        formato = "docx"
    else:
        raise ValueError(f"formato não suportado para o modo cego: {source.suffix}")
    return {
        "fonte": str(source).replace("\\", "/"),
        "formato": formato,
        "gerado_por": "nenhum — modo cego, só extração (sem parser)",
        "rotulado": False,
        "texto_bruto": texto_bruto,
        "exercicios": [],
    }




def already_labeled(path: Path) -> bool:
    if not path.exists():
        return False
    try:
        return bool(json.loads(path.read_text(encoding="utf-8")).get("rotulado"))
    except (json.JSONDecodeError, OSError):
        return False


def gerar(sources: list[Path], destino_dir: Path, construir) -> tuple[int, int, int]:
    destino_dir.mkdir(parents=True, exist_ok=True)
    gerados = pulados_rotulados = erros = 0
    for source in sources:
        destino = gabarito_path(source, destino_dir)
        if already_labeled(destino):
            print(f"pulado (já rotulado): {destino.name}")
            pulados_rotulados += 1
            continue
        try:
            skeleton = construir(source)
        except EXPECTED_ERRORS as error:
            print(f"erro: {source}: {friendly_message(error, source)}")
            erros += 1
            continue
        destino.write_text(
            json.dumps(skeleton, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        resumo = (
            f"{len(skeleton['exercicios'])} exercício(s)"
            if skeleton["exercicios"] or "texto_bruto" not in skeleton
            else f"{len(skeleton['texto_bruto'])} caractere(s), sem segmentação"
        )
        print(f"gravado: {destino.name} ({resumo})")
        gerados += 1
    return gerados, pulados_rotulados, erros


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--modo", choices=("fixtures", "cego"), default="fixtures",
        help="fixtures (padrão): parser atual sobre tests/fixtures/. "
             "cego: só extração, sem parser, sobre --entrada.",
    )
    parser.add_argument(
        "--entrada", type=Path, default=None,
        help="pasta com os .txt/.docx reais — só com --modo cego",
    )
    parser.add_argument(
        "caminhos", nargs="*", type=Path,
        help="arquivos específicos a gerar — só com --modo fixtures; sem nenhum, usa todos os fixtures",
    )
    args = parser.parse_args(argv)
    if args.modo == "cego" and args.entrada is None:
        parser.error("--modo cego exige --entrada PASTA")
    if args.modo == "fixtures" and args.entrada is not None:
        parser.error("--entrada só é aceito com --modo cego")
    if args.modo == "cego" and args.caminhos:
        parser.error("--modo cego não aceita caminhos avulsos; use --entrada PASTA")
    return args


def main(argv: list[str]) -> int:
    args = parse_args(argv)

    if args.modo == "cego":
        if not args.entrada.is_dir():
            print(f"erro: {args.entrada} não é uma pasta")
            return 1
        sources = sorted(p for p in args.entrada.iterdir() if p.suffix.lower() in (".txt", ".docx"))
        if not sources:
            print(f"nenhum .txt/.docx em {args.entrada}")
            return 0
        gerados, pulados, erros = gerar(sources, GABARITOS_REAIS_DIR, build_skeleton_cego)
    else:
        sources = args.caminhos or [*FIXTURES_TXT, *FIXTURES_DOCX]
        gerados, pulados, erros = gerar(sources, GABARITOS_DIR, build_skeleton_fixtures)

    print(f"\n{gerados} gerado(s), {pulados} já rotulado(s) (preservado(s)), {erros} erro(s)")
    return 1 if erros and not gerados else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
