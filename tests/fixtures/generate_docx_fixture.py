"""Gera os fixtures DOCX usados por ``tests/unit/test_docx_extractor.py``."""

import base64
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from docx.opc.constants import RELATIONSHIP_TYPE

from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Pt

DESTINATION = Path(__file__).parent / "docx" / "test_formatting.docx"
HYPERLINK_DESTINATION = Path(__file__).parent / "docx" / "test_hyperlinks.docx"
EXAM_DESTINATION = Path(__file__).parent / "docx" / "test_exam.docx"
MATH_DESTINATION = Path(__file__).parent / "docx" / "test_math.docx"
IMAGE_DESTINATION = Path(__file__).parent / "docx" / "test_images.docx"
MIXED_STYLES_DESTINATION = Path(__file__).parent / "docx" / "test_mixed_styles.docx"
CHEMISTRY_DESTINATION = Path(__file__).parent / "docx" / "test_chemistry.docx"
SHIFTED_MARKS_DESTINATION = Path(__file__).parent / "docx" / "test_shifted_marks.docx"

PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)
GIF_1X1 = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_R_EMBED = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"


def add_image(run, data=PNG_1X1):

    run.add_picture(BytesIO(data))


def add_image_reusing_part(run, source_run):

    source = source_run._r.find(f"{_W}drawing")
    drawing = deepcopy(source)
    part = run.part
    blip = drawing.find(f".//{_A}blip")
    image_part = part.related_parts[blip.get(_R_EMBED)]
    new_id = part.rels._next_rId
    part.rels.add_relationship(RELATIONSHIP_TYPE.IMAGE, image_part, new_id)
    blip.set(_R_EMBED, new_id)
    run._r.append(drawing)


def add_hyperlink(paragraph, text, url, bold=False, italic=False):

    relationship_id = paragraph.part.relate_to(
        url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True
    )
    properties = (
        ("<w:b/>" if bold else "")
        + ("<w:i/>" if italic else "")
        + '<w:color w:val="0563C1"/><w:u w:val="single"/>'
    )
    paragraph._p.append(
        parse_xml(
            f'<w:hyperlink {nsdecls("w", "r")} r:id="{relationship_id}">'
            f"<w:r><w:rPr>{properties}</w:rPr>"
            f'<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'
            "</w:hyperlink>"
        )
    )


def add_equation(paragraph, text):

    paragraph._p.append(
        parse_xml(f'<m:oMath {nsdecls("m")}><m:r><m:t>{escape(text)}</m:t></m:r></m:oMath>')
    )


def build_document() -> Document:

    document = Document()

    document.add_paragraph("Leia o texto abaixo com atenção antes de responder.")

    negrito = document.add_paragraph()
    negrito.add_run("Assinale a alternativa ")
    negrito.add_run("correta").bold = True
    negrito.add_run(" sobre o tema.")

    italico = document.add_paragraph()
    italico.add_run("O termo ")
    italico.add_run("fotossíntese").italic = True
    italico.add_run(" vem do grego.")

    ambos = document.add_paragraph()
    ambos.add_run("Atenção: ")
    run_ambos = ambos.add_run("todas as questões")
    run_ambos.bold = True
    run_ambos.italic = True
    ambos.add_run(" valem nota.")

    document.add_paragraph()

    return document


def build_hyperlink_document() -> Document:

    document = Document()

    referencia = document.add_paragraph()
    referencia.add_run("Disponível em: ")
    add_hyperlink(referencia, "www.exemplo.com.br", "https://www.exemplo.com.br")
    referencia.add_run(". Acesso em: 10 jan. 2025.")

    negrito = document.add_paragraph()
    negrito.add_run("Leia ")
    add_hyperlink(negrito, "o texto em negrito", "https://exemplo.org/texto", bold=True)
    negrito.add_run(" e responda.")

    dois = document.add_paragraph()
    add_hyperlink(dois, "primeiro", "https://exemplo.org/1")
    dois.add_run(" e ")
    add_hyperlink(dois, "segundo", "https://exemplo.org/2", italic=True)

    somente = document.add_paragraph()
    add_hyperlink(somente, "somente link", "https://exemplo.org/unico")

    equacao = document.add_paragraph()
    equacao.add_run("Calcule ")
    add_equation(equacao, "x2")
    equacao.add_run(" depois ")
    add_hyperlink(equacao, "aqui", "https://exemplo.org/calculo")
    equacao.add_run(" fim.")

    return document


def build_exam_document() -> Document:

    document = Document()

    titulo = document.add_paragraph()
    titulo.add_run("PROVA DE HISTÓRIA").bold = True

    fonte = document.add_paragraph()
    fonte.add_run("Fonte: ")
    add_hyperlink(fonte, "www.exemplo.com.br", "https://www.exemplo.com.br")

    document.add_paragraph()

    primeiro = document.add_paragraph()
    primeiro.add_run("1. ")
    primeiro.add_run("Qual foi a causa principal da Revolução Francesa?").bold = True
    document.add_paragraph("a) A crise financeira")
    alternativa = document.add_paragraph()
    alternativa.add_run("b) ")
    alternativa.add_run("A invasão estrangeira").italic = True

    document.add_paragraph()

    segundo = document.add_paragraph()
    segundo.add_run("2. Leia o texto (disponível em: ")
    add_hyperlink(segundo, "www.exemplo.com/texto", "https://www.exemplo.com/texto")
    segundo.add_run(") e explique.")

    return document




def _math_run(text):
    return (
        '<m:r><w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/></w:rPr>'
        f"<m:t>{escape(text)}</m:t></m:r>"
    )


def _superscript(base, exponent):
    return (
        f"<m:sSup><m:e>{_math_run(base)}</m:e><m:sup>{_math_run(exponent)}</m:sup></m:sSup>"
    )


def _fraction(numerator, denominator):
    return f"<m:f><m:num>{numerator}</m:num><m:den>{denominator}</m:den></m:f>"


def _omml(content, display=False):
    tag = "oMathPara" if display else "oMath"
    inner = f"<m:oMath>{content}</m:oMath>" if display else content
    return f'<m:{tag} {nsdecls("m", "w")}>{inner}</m:{tag}>'


OMML_E_MC2 = _omml(_math_run("E=m") + _superscript("c", "2"))
OMML_X_SQUARED = _omml(_superscript("x", "2"))
OMML_ONE_HALF = _omml(_fraction(_math_run("1"), _math_run("2")))
OMML_THREE_QUARTERS = _omml(_fraction(_math_run("3"), _math_run("4")))
OMML_QUADRATIC_FORMULA = _omml(
    _math_run("x=")
    + _fraction(
        _math_run("−b±")
        + "<m:rad><m:radPr><m:degHide m:val=\"1\"/></m:radPr><m:deg/>"
        + f"<m:e>{_superscript('b', '2')}{_math_run('−4ac')}</m:e></m:rad>",
        _math_run("2a"),
    ),
    display=True,
)


def add_omml(paragraph, omml):

    paragraph._p.append(parse_xml(omml))


def build_math_document() -> Document:

    document = Document()

    titulo = document.add_paragraph()
    titulo.add_run("PROVA DE MATEMÁTICA").bold = True

    formula = document.add_paragraph()
    formula.add_run("Use a fórmula ")
    add_omml(formula, OMML_E_MC2)
    formula.add_run(" quando necessário.")

    document.add_paragraph()

    primeiro = document.add_paragraph()
    primeiro.add_run("1. Qual é o valor de ")
    add_omml(primeiro, OMML_X_SQUARED)
    primeiro.add_run(" quando x = 3?")

    alternativa_a = document.add_paragraph()
    alternativa_a.add_run("a) ")
    add_omml(alternativa_a, OMML_ONE_HALF)

    alternativa_b = document.add_paragraph()
    alternativa_b.add_run("b) ")
    add_omml(alternativa_b, OMML_THREE_QUARTERS)
    alternativa_b.add_run(" do total")

    document.add_paragraph()

    document.add_paragraph("2. Resolva a equação:")
    add_omml(document.add_paragraph(), OMML_QUADRATIC_FORMULA)
    document.add_paragraph("a) x = 2")
    document.add_paragraph("b) x = 3")

    return document


def build_image_document() -> Document:

    document = Document()

    titulo = document.add_paragraph()
    titulo.add_run("PROVA COM IMAGENS").bold = True

    figura = document.add_paragraph()
    misto = figura.add_run("Observe a figura ")
    add_image(misto)
    figura.add_run(" antes de responder.")

    document.add_paragraph()

    primeiro = document.add_paragraph()
    primeiro.add_run("1. Qual é o valor de ")
    add_image(primeiro.add_run())
    primeiro.add_run(" nesse caso?")

    so_imagem = document.add_paragraph()
    so_imagem.add_run("a) ")
    alternativa_a = so_imagem.add_run()
    add_image(alternativa_a)

    document.add_paragraph("b) 2π do total")

    imagem_e_texto = document.add_paragraph()
    imagem_e_texto.add_run("c) ")
    add_image_reusing_part(imagem_e_texto.add_run(), alternativa_a)
    imagem_e_texto.add_run(" do volume inicial")

    document.add_paragraph()

    segundo = document.add_paragraph()
    segundo.add_run("2. Compare ")
    add_image(segundo.add_run(), data=GIF_1X1)
    segundo.add_run(" com ")
    add_omml(segundo, OMML_X_SQUARED)
    segundo.add_run(" e conclua.")
    document.add_paragraph("a) São iguais")
    document.add_paragraph("b) São diferentes")

    document.add_paragraph()

    document.add_paragraph("3. Questão sem imagem nenhuma.")
    document.add_paragraph("a) Verdadeiro")
    document.add_paragraph("b) Falso")

    return document


def build_mixed_styles_document() -> Document:

    document = Document()

    titulo = document.add_paragraph()
    titulo.add_run("LISTA DE REVISÃO").bold = True

    cabecalho = document.add_paragraph()
    identificacao = cabecalho.add_run("Aluno(a): ____________")
    identificacao.add_break()
    identificacao.add_text("Turma: ____")

    document.add_paragraph("Responda às questões a seguir.")

    document.add_paragraph()

    primeiro = document.add_paragraph()
    primeiro.add_run("3. Qual é a ")
    primeiro.add_run("capital").bold = True
    primeiro.add_run(" do Brasil?")
    document.add_paragraph("A) Brasília")
    italica = document.add_paragraph()
    italica.add_run("B) ")
    italica.add_run("Rio de Janeiro").italic = True

    document.add_paragraph()

    segundo = document.add_paragraph()
    segundo.add_run("7. Calcule ")
    add_omml(segundo, OMML_X_SQUARED)
    segundo.add_run(" para x = 3.")
    so_equacao = document.add_paragraph()
    so_equacao.add_run("(a) ")
    add_omml(so_equacao, OMML_ONE_HALF)
    riscada = document.add_paragraph()
    riscada.add_run("(b) ")
    riscada.add_run("9").font.strike = True
    document.add_paragraph("(c) 12")

    document.add_paragraph()

    terceiro = document.add_paragraph()
    terceiro.add_run("12. Observe a figura ")
    add_image(terceiro.add_run())
    document.add_paragraph("e responda:")
    alternativa = document.add_paragraph()
    alternativa.add_run("a) ")
    add_image(alternativa.add_run())
    alternativa.add_run(" do total")
    document.add_paragraph("b) Nenhuma das anteriores")

    return document


def _formula(paragraph, *pieces, bold=False):

    for piece in pieces:
        if piece.startswith("_"):
            run = paragraph.add_run(piece[1:])
            run.font.subscript = True
        elif piece.startswith("^"):
            run = paragraph.add_run(piece[1:])
            run.font.superscript = True
        else:
            run = paragraph.add_run(piece)
        if bold:
            run.bold = True


def build_chemistry_document() -> Document:

    document = Document()
    document.add_paragraph("QUÍMICA — REAÇÕES E ÍONS")
    document.add_paragraph()

    primeiro = document.add_paragraph()
    _formula(
        primeiro,
        "1. A cal virgem (CaO) reage com a água: CaO + H", "_2", "O → Ca(OH)", "_2",
        ", que se dissocia em Ca", "^2+", " e 2 OH", "^-",
        ". Qual é o número de oxidação do cálcio no íon formado?",
    )
    for alternativa in ("a) +1", "b) +2", "c) -2", "d) zero"):
        document.add_paragraph(alternativa)

    document.add_paragraph()

    segundo = document.add_paragraph()
    _formula(
        segundo,
        "2. O calcário (CaCO", "_3", ") é formado pelos íons Ca", "^2+",
        " e carbonato. Qual é a fórmula do íon carbonato?",
    )
    a = document.add_paragraph("a) ")
    _formula(a, "CO", "_2")
    b = document.add_paragraph("b) ")
    _formula(b, "CO", "_3", "^2-", bold=True)
    c = document.add_paragraph("c) ")
    _formula(c, "H", "_2", "CO", "_3")
    document.add_paragraph("d) CO")

    return document


def add_shifted(paragraph, text, position=None, size=None):

    run = paragraph.add_run(text)
    if size is not None:
        run.font.size = Pt(size / 2)
    if position is not None:
        element = parse_xml(f'<w:position {nsdecls("w")} w:val="{position}"/>')
        run._r.get_or_add_rPr().insert_element_before(element, "w:sz", "w:szCs")
    return run


def build_shifted_marks_document() -> Document:

    document = Document()

    document.add_paragraph().add_run("1. Considere as reações:").font.size = Pt(14)

    reacao = document.add_paragraph()
    add_shifted(reacao, "I. CaO(s) + H", size=28)
    add_shifted(reacao, "2", position=-1, size=16)
    add_shifted(reacao, "O(ℓ) ⇌ Ca", size=28)
    add_shifted(reacao, "2+", position=5, size=16)
    add_shifted(reacao, "(aq) + 2OH", size=28)
    add_shifted(reacao, "−", position=9, size=28)
    add_shifted(reacao, " (aq)", size=28)

    credito = document.add_paragraph()
    add_shifted(credito, "“", position=-2)
    add_shifted(credito, "Boletim Escolar Imaginário, 2001-02”. ", position=-1, size=16)
    add_shifted(credito, "In: ", position=-1, size=16)
    add_shifted(credito, "Arquivo de Exemplos", position=-2, size=24)
    add_shifted(credito, ".", position=-1, size=16)

    document.add_paragraph().add_run("Que espécie tem carga negativa?").font.size = Pt(14)

    alternativa = document.add_paragraph()
    add_shifted(alternativa, "A) o SO", size=28)
    add_shifted(alternativa, "4", position=-1, size=16)
    add_shifted(alternativa, "2−", position=5, size=16)
    document.add_paragraph().add_run("B) nenhum").font.size = Pt(14)

    document.add_paragraph()

    document.add_paragraph("2. Sem fórmula nenhuma.")
    document.add_paragraph("A) sim")
    document.add_paragraph("B) não")

    return document


def main() -> None:
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    build_document().save(DESTINATION)
    print(f"fixture gerado: {DESTINATION}")
    build_hyperlink_document().save(HYPERLINK_DESTINATION)
    print(f"fixture gerado: {HYPERLINK_DESTINATION}")
    build_exam_document().save(EXAM_DESTINATION)
    print(f"fixture gerado: {EXAM_DESTINATION}")
    build_math_document().save(MATH_DESTINATION)
    print(f"fixture gerado: {MATH_DESTINATION}")
    build_image_document().save(IMAGE_DESTINATION)
    print(f"fixture gerado: {IMAGE_DESTINATION}")
    build_mixed_styles_document().save(MIXED_STYLES_DESTINATION)
    print(f"fixture gerado: {MIXED_STYLES_DESTINATION}")
    build_chemistry_document().save(CHEMISTRY_DESTINATION)
    print(f"fixture gerado: {CHEMISTRY_DESTINATION}")
    build_shifted_marks_document().save(SHIFTED_MARKS_DESTINATION)
    print(f"fixture gerado: {SHIFTED_MARKS_DESTINATION}")


if __name__ == "__main__":
    main()
