from __future__ import annotations

import argparse
import os
import sys
from dataclasses import replace
from collections.abc import Sequence
from pathlib import Path

from exercise_formatter.output.docx_writer import ExamLayout, MathDisplay, write_docx
from exercise_formatter.output.pdf_writer import require_soffice, write_pdf
from exercise_formatter.pipeline.json_export import to_json
from exercise_formatter.output.model_docx import MODES_MANUAL
from exercise_formatter.pipeline.model import (
    ManualMark,
    ModelError,
    ModelSource,
    inspect_model,
    list_model_blocks,
    plan_model,
)
from exercise_formatter.pipeline.messages import (
    EXPECTED_ERRORS,
    WORD_NUMBERING_HINT,
    discarded_message,
    friendly_message,
    write_failure_message,
)
from exercise_formatter.pipeline.output_paths import same_file
from exercise_formatter.pipeline.pipeline import run_file

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_NEEDS_MARK = 3

DEFAULT_COLUMNS = 1


class CliError(Exception):
    """Falha esperada de uso (arquivo ausente, ilegível, etc.), já com mensagem pronta para o usuário."""


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m exercise_formatter",
        description=(
            "Extrai a estrutura (enunciado, alternativas, confiança) dos "
            "exercícios de um arquivo TXT ou DOCX e a exporta como JSON. O "
            "texto original é preservado sem nenhuma alteração. O formato é "
            "escolhido pela extensão do arquivo. DOCX exige a dependência "
            "opcional: pip install \"exercise-formatter[docx]\"."
        ),
    )
    parser.add_argument(
        "input", metavar="ARQUIVO", nargs="?",
        help="caminho do arquivo de entrada (.txt, .docx ou .pdf); dispensável só com "
        "--inspect-model e --list-model-blocks",
    )
    parser.add_argument(
        "-o",
        "--output",
        metavar="SAIDA",
        help=(
            "arquivo onde gravar o JSON (UTF-8; sobrescreve se já existir). "
            "Sem esta opção e sem --output-docx, o JSON é escrito na saída "
            "padrão."
        ),
    )
    parser.add_argument(
        "--output-docx",
        metavar="SAIDA_DOCX",
        help=(
            "arquivo .docx onde gravar a prova reorganizada (exercícios "
            "renumerados a partir de 1 e alternativas padronizadas em "
            '"a)"; sobrescreve se já existir). Pode ser usada junto com '
            "--output, na mesma execução. Exige a dependência opcional: "
            'pip install "exercise-formatter[docx]".'
        ),
    )
    parser.add_argument(
        "--columns",
        metavar="N",
        type=int,
        choices=(1, 2),
        default=None,
        help=(
            "número de colunas do .docx ou do PDF gerado: 1 (padrão) ou 2. "
            "Só com --output-docx ou --output-pdf."
        ),
    )
    parser.add_argument(
        "--math",
        choices=[choice.value for choice in MathDisplay],
        default=None,
        help=(
            "como as fórmulas recortadas de um PDF vão para o .docx ou o PDF: "
            "auto (padrão: fórmula em destaque como imagem; fórmula no meio do "
            "texto como texto, e como imagem da linha inteira só quando o texto "
            "dela não resolveu bem: caractere U+FFFD, peças empilhadas, soma ou "
            "radical em pedaços), text (tudo como texto, como antes dos recortes) "
            "ou images (toda fórmula como imagem, a do meio do texto pela linha "
            "inteira). Só com --output-docx ou --output-pdf."
        ),
    )
    parser.add_argument(
        "--figures",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            "figuras vetoriais recortadas de um PDF como imagem (padrão); com "
            "--no-figures, vai o texto dos rótulos delas no lugar. Só com "
            "--output-docx ou --output-pdf."
        ),
    )
    parser.add_argument(
        "--solutions",
        action="store_true",
        help=(
            "inclui no .docx e no PDF os exercícios que o documento traz como "
            "solução (a lista de soluções que vem depois dos enunciados, num "
            "PDF): por padrão ficam de fora, como desmarcados na interface. O "
            "JSON traz todos, sempre. Só com --output-docx ou --output-pdf."
        ),
    )
    parser.add_argument(
        "--output-pdf",
        metavar="SAIDA_PDF",
        help=(
            "arquivo .pdf onde gravar a prova reorganizada (o mesmo conteúdo do "
            "--output-docx, convertido; sobrescreve se já existir). Pode ser usada "
            "junto com --output e --output-docx. Exige o LibreOffice, procurado no "
            "PATH e nas pastas de instalação padrão."
        ),
    )
    parser.add_argument(
        "--model",
        metavar="MODELO",
        help=(
            "modelo de prova (.docx ou .dotx): a saída Word e PDF é o modelo duplicado, com o "
            "cabeçalho, o rodapé, as margens, as bordas de página e os estilos dele, e as questões "
            "inseridas onde ele manda ({{QUESTOES}} num parágrafo, ou as questões de exemplo dele). "
            "As colunas são as do modelo; --columns vale só para a faixa das questões. Só com "
            "--output-docx ou --output-pdf."
        ),
    )
    parser.add_argument(
        "--preamble",
        action="store_true",
        help=(
            "com --model, inclui o texto introdutório do documento original (o que vem antes da "
            "primeira questão), que por padrão fica de fora: o modelo tem o dele. O JSON o traz "
            "sempre. Só com --model."
        ),
    )
    parser.add_argument(
        "--field",
        metavar="NOME=VALOR",
        action="append",
        default=None,
        help=(
            "valor de um campo do modelo ({docente}, {disciplina}, {serie}, {turma}, {estudante}, "
            "{cidade}, {data}); repetível; para data, auto é a data de hoje. Só com --model."
        ),
    )
    parser.add_argument(
        "--insert-at",
        metavar="CAMINHO",
        help=(
            "marcação manual do lugar das questões no modelo, pelo caminho do bloco (veja "
            "--list-model-blocks): o índice do bloco (12) ou tabela/linha/coluna/parágrafo "
            "(3/0/1/0). Só com --model, e só vale quando o modelo não tem o marcador {{QUESTOES}}."
        ),
    )
    parser.add_argument(
        "--insert-mode",
        choices=MODES_MANUAL,
        default=None,
        help="como inserir em --insert-at: before (antes do bloco, padrão), after ou replace.",
    )
    parser.add_argument(
        "--replace-through",
        metavar="CAMINHO",
        help=(
            "com --insert-at e --insert-mode replace: o bloco final (nível superior) da faixa de "
            "questões de exemplo a substituir."
        ),
    )
    parser.add_argument(
        "--list-model-blocks",
        metavar="MODELO",
        help=(
            "lista os blocos do corpo do modelo (caminho, tipo, estilo e os 60 primeiros "
            "caracteres), marcando com * os candidatos sugeridos. Só leitura."
        ),
    )
    parser.add_argument(
        "--inspect-model",
        metavar="MODELO",
        help=(
            "mostra o que o programa entende do modelo: o estado e o modo de inserção, os blocos que "
            "o modo automático removeria, os campos, o estilo das questões, as fontes, as colunas, "
            "as bordas e o cabeçalho da primeira página, e os erros. Só leitura."
        ),
    )
    return parser


def _check_input(input_path: Path) -> None:
    if not input_path.exists():
        raise CliError(f"arquivo não encontrado: {input_path}")
    if not input_path.is_file():
        raise CliError(f"o caminho não é um arquivo: {input_path}")


def _check_output(input_path: Path, output_path: Path, model_path: Path | None = None) -> None:
    if output_path.is_dir():
        raise CliError(f"o caminho de saída é um diretório: {output_path}")
    parent = output_path.parent
    if not parent.exists():
        raise CliError(f"o diretório de saída não existe: {parent}")
    if same_file(input_path, output_path):
        raise CliError(
            f"o arquivo de saída é o mesmo da entrada ({input_path}); "
            "escolha outro caminho para não sobrescrever o original"
        )
    if model_path is not None and same_file(model_path, output_path):
        raise CliError(
            f"o arquivo de saída é o mesmo do modelo ({model_path}); "
            "escolha outro caminho para não sobrescrever o modelo"
        )


def _configure_streams() -> None:
    for stream, options in (
        (sys.stdout, {"encoding": "utf-8", "newline": "\n"}),
        (sys.stderr, {"encoding": "utf-8"}),
    ):
        try:
            stream.reconfigure(**options)
        except (AttributeError, ValueError):
            pass


def _execute(args: argparse.Namespace) -> int:
    input_path = Path(args.input)
    output_path = Path(args.output) if args.output is not None else None
    docx_path = Path(args.output_docx) if args.output_docx is not None else None
    pdf_path = Path(args.output_pdf) if args.output_pdf is not None else None

    _check_input(input_path)
    named = {"--output": output_path, "--output-docx": docx_path, "--output-pdf": pdf_path}
    chosen = [(flag, path) for flag, path in named.items() if path is not None]
    model_path = Path(args.model) if args.model is not None else None
    for _, path in chosen:
        _check_output(input_path, path, model_path)
    for index, (first_flag, first) in enumerate(chosen):
        for second_flag, second in chosen[index + 1 :]:
            if _same_path(first, second):
                raise CliError(
                    f"{first_flag} e {second_flag} apontam para o mesmo arquivo "
                    f"({first}); um sobrescreveria o outro"
                )
    if pdf_path is not None:
        try:
            require_soffice()
        except ImportError as error:
            raise CliError(write_failure_message(error, pdf_path)) from error
    model = _model_source(args)

    try:
        document = run_file(input_path)
    except EXPECTED_ERRORS as error:
        raise CliError(friendly_message(error, input_path)) from error

    json_text = to_json(document)

    if not document.exercises:
        print(f"aviso: nenhum exercício identificado em {input_path}", file=sys.stderr)
        if document.source_format == "docx":
            print(WORD_NUMBERING_HINT, file=sys.stderr)

    discarded = discarded_message(document.discarded)
    if discarded:
        print(f"aviso: {discarded}", file=sys.stderr)

    if output_path is None and docx_path is None and pdf_path is None:
        sys.stdout.write(json_text + "\n")
        return EXIT_OK

    if output_path is not None:
        try:
            output_path.write_text(json_text + "\n", encoding="utf-8", newline="\n")
        except OSError as error:
            raise CliError(write_failure_message(error, output_path)) from error
        _report_written(document, output_path)

    if docx_path is not None or pdf_path is not None:
        document = _without_solutions(document, args.solutions)

    if docx_path is not None:
        columns = args.columns if args.columns is not None else DEFAULT_COLUMNS
        extra = {} if model is None else {"model": model}
        try:
            write_docx(document, docx_path, _layout(args, columns), **extra)
        except (OSError, ImportError, ModelError) as error:
            raise CliError(_write_error(error, docx_path)) from error
        _report_written(document, docx_path, _columns_note(columns, model))
        _report_model(model)

    if pdf_path is not None:
        columns = args.columns if args.columns is not None else DEFAULT_COLUMNS
        extra = {} if model is None else {"model": model}
        try:
            write_pdf(document, pdf_path, _layout(args, columns), **extra)
        except (OSError, ImportError, ModelError) as error:
            raise CliError(_write_error(error, pdf_path)) from error
        _report_written(document, pdf_path, _columns_note(columns, model))
        _report_model(model)

    return EXIT_OK


def _without_solutions(document, include: bool):
    solutions = [e for e in document.exercises if e.kind.value == "solution"]
    if include or not solutions:
        return document
    print(
        f"{len(solutions)} exercício(s) de solução ficaram de fora do Word/PDF "
        "(use --solutions para incluí-los; o JSON traz todos)",
        file=sys.stderr,
    )
    return replace(document, exercises=[e for e in document.exercises if e.kind.value != "solution"])


def _layout(args: argparse.Namespace, columns: int) -> ExamLayout:
    return ExamLayout(
        columns=columns,
        math=args.math or MathDisplay.AUTO,
        figures=True if args.figures is None else args.figures,
    )


def _write_error(error: Exception, path: Path) -> str:
    return str(error) if isinstance(error, ModelError) else write_failure_message(error, path)


def _columns_note(columns: int, model) -> str:
    if model is None:
        return f" ({columns} coluna{'s' if columns > 1 else ''})"
    if model.columns is None:
        return " (colunas do modelo)"
    return f" (modelo; {model.columns} coluna{'s' if model.columns > 1 else ''} na faixa das questões)"


def _report_model(model) -> None:
    result = None if model is None else model.last_result
    if result is None:
        return
    for warning in result.warnings:
        print(f"aviso: {warning}", file=sys.stderr)
    print(
        "estilo das questões: enunciado, " + result.question_style["statement"]
        + "; alternativas, " + result.question_style["alternative"],
        file=sys.stderr,
    )


def _parse_fields(parser: argparse.ArgumentParser, values) -> dict[str, str]:
    fields: dict[str, str] = {}
    for value in values or ():
        name, separator, text = value.partition("=")
        if not separator or not name.strip():
            parser.error(f"--field espera NOME=VALOR, recebido {value!r}")
        fields[name.strip()] = text
    return fields


def _mark(args: argparse.Namespace) -> ManualMark | None:
    if args.insert_at is None:
        return None
    return ManualMark(args.insert_at, args.insert_mode or "before", args.replace_through)


class NeedsMark(Exception):
    """O modelo precisa que o professor marque o lugar das questões (``plan`` traz o resto)."""

    def __init__(self, plan) -> None:
        super().__init__(plan.message)
        self.plan = plan


def _model_source(args: argparse.Namespace):
    if args.model is None:
        return None
    mark = _mark(args)
    try:
        plan = plan_model(args.model, mark)
        source = ModelSource(Path(args.model), args.fields, mark, args.columns, include_preamble=args.preamble)
    except (ModelError, ImportError) as error:
        raise CliError(str(error)) from error
    if not plan.ready:
        raise NeedsMark(plan)
    return source


def _print_needs_mark(plan) -> None:
    print(f"erro: {plan.message}", file=sys.stderr)
    for reason in plan.warnings:
        print(f"  motivo: {reason}", file=sys.stderr)
    if plan.status == "needs_user_mark":
        print(
            "  Como agir: veja os blocos do modelo com --list-model-blocks MODELO e marque o lugar com "
            "--insert-at CAMINHO [--insert-mode before|after|replace] [--replace-through CAMINHO]; "
            "ou escreva {{QUESTOES}} sozinho em um parágrafo do modelo.",
            file=sys.stderr,
        )
        for block in plan.candidates:
            print(f"  candidato {block.path}  {_KIND_LABELS.get(block.kind, block.kind)}  {block.style}  {block.text!r}", file=sys.stderr)
    else:
        print("  Como agir: só o marcador resolve; --insert-at não vale para este modelo.", file=sys.stderr)
    print("  Nada foi gravado.", file=sys.stderr)


_KIND_LABELS = {
    "paragraph": "parágrafo", "table": "tabela", "cell": "célula",
    "content_control": "controle de conteúdo", "other": "outro",
}


def _block_line(block, mark: str = " ") -> str:
    label = _KIND_LABELS.get(block.kind, block.kind)
    return f"{mark} {block.path:<10} {label:<10} {block.style:<24} {block.text!r}"


def _model_report(args: argparse.Namespace) -> int:
    if args.list_model_blocks is not None:
        try:
            blocks = list_model_blocks(args.list_model_blocks)
        except (ModelError, ImportError) as error:
            raise CliError(str(error)) from error
        for block in blocks:
            print(_block_line(block, "*" if block.suggested else " "))
        print("(* = candidato sugerido; use o caminho em --insert-at)", file=sys.stderr)
        return EXIT_OK
    inspection = inspect_model(args.inspect_model)
    print(f"modelo: {args.inspect_model}")
    if inspection.errors:
        for error in inspection.errors:
            print(f"erro: {error}")
        return EXIT_ERROR
    plan = inspection.plan
    print(f"estado: {plan.status}")
    print(f"modo de inserção: {plan.mode or '(nenhum: o lugar não está decidido)'}")
    if plan.message:
        print(f"mensagem: {plan.message}")
    if plan.removed:
        print(f"blocos que o modo automático removeria ({len(plan.removed)}):")
        for block in plan.removed:
            print(_block_line(block))
    if plan.candidates:
        print("candidatos (para --insert-at):")
        for block in plan.candidates:
            print(_block_line(block))
    print("campos encontrados:" + ("" if inspection.tokens else " nenhum"))
    for part, tokens in inspection.tokens.items():
        print(f"  {part}: {' '.join(tokens)}")
    print(f"estilo do enunciado: {inspection.question_style['statement']}")
    print(f"estilo das alternativas: {inspection.question_style['alternative']}")
    print("fontes:" + ("" if inspection.fonts else " nenhuma declarada"))
    for name, equivalent in inspection.fonts:
        print(f"  {name} -> {equivalent or 'sem equivalente livre no LibreOffice embutido'}")
    for section in inspection.sections:
        features = [f"{section['columns']} coluna(s)"]
        features.append("com bordas de página" if section["page_borders"] else "sem bordas de página")
        features.append(
            "cabeçalho diferente na primeira página" if section["different_first_page"]
            else "mesmo cabeçalho na primeira página"
        )
        print(f"seção {section['number']}: " + ", ".join(features))
    print("cabeçalho diferente nas páginas pares: " + ("sim" if inspection.even_odd_headers else "não"))
    for warning in [*plan.warnings, *inspection.font_warnings]:
        print(f"aviso: {warning}")
    if inspection.macros:
        print("aviso: o modelo tem macros, que não são preservadas")
    return EXIT_OK


def _same_path(first: Path, second: Path) -> bool:
    return same_file(first, second)


def _report_written(document, path: Path, suffix: str = "") -> None:
    print(
        f"{len(document.exercises)} exercício(s) gravado(s) em {path}{suffix}",
        file=sys.stderr,
    )


def main(argv: Sequence[str] | None = None) -> int:
    _configure_streams()
    parser = _build_parser()
    args = parser.parse_args(argv)
    args.fields = _parse_fields(parser, args.field)
    if args.inspect_model is not None or args.list_model_blocks is not None:
        if args.inspect_model is not None and args.list_model_blocks is not None:
            parser.error("--inspect-model e --list-model-blocks não podem ser usadas juntas")
        if args.input is not None:
            parser.error("--inspect-model e --list-model-blocks são só leitura e dispensam o ARQUIVO de entrada")
        try:
            return _model_report(args)
        except CliError as error:
            print(f"erro: {error}", file=sys.stderr)
            return EXIT_ERROR
    if args.input is None:
        parser.error("o argumento ARQUIVO é obrigatório (só --inspect-model e --list-model-blocks dispensam)")
    no_document = args.output_docx is None and args.output_pdf is None
    for option, value in (
        ("--columns", args.columns), ("--math", args.math), ("--figures", args.figures),
        ("--solutions", True if args.solutions else None), ("--model", args.model),
    ):
        if value is not None and no_document:
            parser.error(f"{option} só tem efeito com --output-docx ou --output-pdf")
    for option, value in (
        ("--field", args.field), ("--insert-at", args.insert_at), ("--insert-mode", args.insert_mode),
        ("--replace-through", args.replace_through), ("--preamble", True if args.preamble else None),
    ):
        if value is not None and args.model is None:
            parser.error(f"{option} só tem efeito com --model")
    for option, value in (("--insert-mode", args.insert_mode), ("--replace-through", args.replace_through)):
        if value is not None and args.insert_at is None:
            parser.error(f"{option} só tem efeito com --insert-at")
    try:
        return _execute(args)
    except CliError as error:
        print(f"erro: {error}", file=sys.stderr)
        return EXIT_ERROR
    except NeedsMark as needs:
        _print_needs_mark(needs.plan)
        return EXIT_NEEDS_MARK
