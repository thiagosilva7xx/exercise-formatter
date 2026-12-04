"""Imagens (``w:drawing``) num DOCX: marcador, posição e sinalização."""

import base64
import io
import re
import sys
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("docx", reason="python-docx não instalado (extra 'docx')")

import docx  # noqa: E402
from docx.oxml import parse_xml  # noqa: E402
from docx.oxml.ns import nsdecls  # noqa: E402

from exercise_formatter.domain.document import (  # noqa: E402
    ImageRun,
    MathRun,
    RawParagraph,
    RawRun,
    RichRawDocument,
)
from exercise_formatter.domain.models import (  # noqa: E402
    Block,
    Confidence,
    EquationBlock,
    ImageBlock,
    TextBlock,
)
from exercise_formatter.extraction.docx import DocxExtractor  # noqa: E402
from exercise_formatter.gui_model import (  # noqa: E402
    IMAGE_PLACEHOLDER,
    block_text,
    build_view,
    count_images,
)
from exercise_formatter.parsing.docx_parser import (  # noqa: E402
    INLINE_OBJECT_PLACEHOLDER,
    document_text,
    parse_docx_document,
)
from exercise_formatter.pipeline.json_export import document_to_dict, to_json  # noqa: E402
from exercise_formatter.pipeline.pipeline import run_file  # noqa: E402

FIXTURES = Path(__file__).parent.parent / "fixtures"
IMAGE_FIXTURE = FIXTURES / "docx" / "test_images.docx"
GENERATOR = FIXTURES / "generate_docx_fixture.py"

sys.path.insert(0, str(FIXTURES))
try:
    import generate_docx_fixture  # noqa: E402
finally:
    sys.path.pop(0)

PNG = generate_docx_fixture.PNG_1X1


def _picture(run):
    run.add_picture(io.BytesIO(PNG))


def _extract(build, tmp_path) -> RichRawDocument:

    document = docx.Document()
    build(document)
    path = tmp_path / "montado.docx"
    document.save(path)
    return DocxExtractor(path).extract()


def _kinds(paragraph: RawParagraph) -> list:

    out = []
    for run in paragraph.runs:
        if isinstance(run, ImageRun):
            out.append("img")
        elif isinstance(run, MathRun):
            out.append("eq")
        else:
            out.append(run.text)
    return out


def _shape(blocks: list[Block]) -> list:
    out = []
    for block in blocks:
        if isinstance(block, ImageBlock):
            out.append("img")
        elif isinstance(block, EquationBlock):
            out.append("eq")
        else:
            out.append(block.text)
    return out




def test_image_in_its_own_run_is_extracted_in_place(tmp_path):
    def build(document):
        paragraph = document.add_paragraph()
        paragraph.add_run("antes ")
        _picture(paragraph.add_run())
        paragraph.add_run(" depois")

    assert _kinds(_extract(build, tmp_path).paragraphs[0]) == ["antes ", "img", " depois"]


def test_image_in_the_same_run_as_text_keeps_the_order_inside_the_run(tmp_path):

    def build(document):
        paragraph = document.add_paragraph()
        misto = paragraph.add_run("texto e ")
        _picture(misto)
        paragraph.add_run(" fim")

    assert _kinds(_extract(build, tmp_path).paragraphs[0]) == ["texto e ", "img", " fim"]


def test_text_after_an_image_in_the_same_run_is_not_lost(tmp_path):
    def build(document):
        paragraph = document.add_paragraph()
        run = paragraph.add_run("antes ")
        _picture(run)
        run.add_text(" depois no mesmo run")

    assert _kinds(_extract(build, tmp_path).paragraphs[0]) == ["antes ", "img", " depois no mesmo run"]


def test_several_images_in_one_run_are_all_extracted(tmp_path):
    def build(document):
        paragraph = document.add_paragraph()
        run = paragraph.add_run("a ")
        _picture(run)
        run.add_text(" b ")
        _picture(run)
        run.add_text(" c")

    assert _kinds(_extract(build, tmp_path).paragraphs[0]) == ["a ", "img", " b ", "img", " c"]


def test_a_run_with_only_an_image_produces_no_empty_text_run(tmp_path):
    def build(document):
        _picture(document.add_paragraph().add_run())

    assert _kinds(_extract(build, tmp_path).paragraphs[0]) == ["img"]


def test_image_inside_a_hyperlink_is_extracted(tmp_path):
    def build(document):
        paragraph = document.add_paragraph()
        paragraph.add_run("veja ")
        link = parse_xml(
            f'<w:hyperlink {nsdecls("w")} w:anchor="x"><w:r><w:t>o link</w:t></w:r></w:hyperlink>'
        )
        paragraph._p.append(link)
        run = paragraph.add_run()
        _picture(run)
        link.append(run._r)

    assert _kinds(_extract(build, tmp_path).paragraphs[0]) == ["veja ", "o link", "img"]


def test_image_run_is_not_text():

    run = ImageRun()

    assert not hasattr(run, "text")
    with pytest.raises(AttributeError):
        "".join(r.text for r in [RawRun("a"), run])


def test_paragraphs_without_images_are_untouched(tmp_path):
    def build(document):
        document.add_paragraph("Só texto, sem imagem.")

    paragraph = _extract(build, tmp_path).paragraphs[0]

    assert [type(r).__name__ for r in paragraph.runs] == ["RawRun"]
    assert paragraph.runs[0].text == "Só texto, sem imagem."




def _parse(*paragraphs):
    return parse_docx_document(RichRawDocument(source_path="x.docx", paragraphs=list(paragraphs)))


def P(*runs) -> RawParagraph:
    return RawParagraph(runs=[RawRun(r) if isinstance(r, str) else r for r in runs])


IMG = ImageRun()
EQ = MathRun(xml='<m:oMath xmlns:m="urn:m"><m:r><m:t>x</m:t></m:r></m:oMath>')


def test_each_image_takes_exactly_one_character_in_the_document_text():
    document = RichRawDocument(source_path="x.docx", paragraphs=[P("a ", IMG, " b"), P(IMG, IMG)])

    assert document_text(document) == (
        f"a {INLINE_OBJECT_PLACEHOLDER} b\n{INLINE_OBJECT_PLACEHOLDER}{INLINE_OBJECT_PLACEHOLDER}"
    )


def test_image_becomes_an_image_block_in_place():
    exercises, _ = _parse(P("1. Veja ", IMG, " e responda."), P("a) x"), P("b) y"))

    assert _shape(exercises[0].statement.blocks) == ["Veja ", "img", " e responda."]
    assert isinstance(exercises[0].statement.blocks[1], ImageBlock)


def test_images_and_equations_keep_their_relative_order():
    exercises, _ = _parse(P("1. ", IMG, " com ", EQ, " fim"), P("a) x"), P("b) y"))

    assert _shape(exercises[0].statement.blocks) == ["img", " com ", "eq", " fim"]


def test_an_alternative_that_is_only_an_image_is_not_empty():

    exercises, _ = _parse(P("1. Qual é a razão?"), P("a) ", IMG), P("b) 2π do total"))
    exercise = exercises[0]

    assert [a.label for a in exercise.alternatives] == ["A", "B"]
    assert _shape(exercise.alternatives[0].blocks) == ["img"]
    assert _shape(exercise.alternatives[1].blocks) == ["2π do total"]
    assert "poucas alternativas" not in " ".join(exercise.issues)


def test_a_statement_that_is_only_an_image_is_not_an_empty_statement():
    exercises, _ = _parse(P("1. ", IMG), P("a) x"), P("b) y"))

    assert _shape(exercises[0].statement.blocks) == ["img"]
    assert "enunciado vazio" not in exercises[0].issues


def test_image_in_the_preamble_is_kept():
    exercises, preamble = _parse(P("Observe ", IMG, " antes."), P("1. Pergunta?"), P("a) x"), P("b) y"))

    assert len(exercises) == 1
    assert _shape(preamble.blocks) == ["Observe ", "img", " antes."]




def test_an_exercise_with_an_image_is_flagged_and_is_no_longer_high():
    exercises, _ = _parse(P("1. Veja ", IMG, "?"), P("a) x"), P("b) y"))
    exercise = exercises[0]

    assert exercise.confidence == Confidence.MEDIUM
    assert exercise.issues == [
        "contém imagem: o conteúdo da figura não é lido como texto"
    ]


def test_the_issue_counts_the_images_of_the_exercise():
    exercises, _ = _parse(P("1. ", IMG, " e ", IMG), P("a) ", IMG), P("b) y"))

    assert exercises[0].issues == [
        "contém 3 imagens: o conteúdo das figuras não é lido como texto"
    ]


def test_an_exercise_without_images_is_untouched():
    exercises, _ = _parse(P("1. Com imagem ", IMG), P("a) x"), P("b) y"), P("2. Sem imagem?"), P("a) x"), P("b) y"))
    com_imagem, sem_imagem = exercises

    assert com_imagem.confidence == Confidence.MEDIUM
    assert sem_imagem.confidence == Confidence.HIGH
    assert sem_imagem.issues == []


def test_an_image_in_the_preamble_alone_flags_no_exercise():
    exercises, preamble = _parse(P("Cabeçalho ", IMG), P("1. Pergunta?"), P("a) x"), P("b) y"))

    assert "img" in _shape(preamble.blocks)
    assert exercises[0].confidence == Confidence.HIGH
    assert exercises[0].issues == []


def test_an_equation_alone_does_not_flag_the_exercise():

    exercises, _ = _parse(P("1. Calcule ", EQ), P("a) x"), P("b) y"))

    assert exercises[0].confidence == Confidence.HIGH
    assert exercises[0].issues == []


def test_confidence_only_goes_down_never_up():

    exercises, _ = _parse(P("1. Veja ", IMG, "?"), P("a) x"), P("b) y"), P("b) z"))
    exercise = exercises[0]

    assert exercise.confidence == Confidence.LOW
    assert any("duplicados" in issue for issue in exercise.issues)
    assert any("contém imagem" in issue for issue in exercise.issues)




def test_preamble_plus_raw_text_still_reconstruct_the_document():
    document = RichRawDocument(
        source_path="x.docx",
        paragraphs=[P("Cabeçalho ", IMG), P(), P("1. ", IMG, " e ", EQ), P("a) ", IMG), P("b) y")],
    )
    text = document_text(document)

    exercises, preamble = parse_docx_document(document)

    first_start = exercises[0].position.start_offset
    assert "".join(e.raw_text for e in exercises) == text[first_start:]
    assert text[:first_start].strip() == "".join(
        b.text if isinstance(b, TextBlock) else INLINE_OBJECT_PLACEHOLDER for b in preamble.blocks
    )


def test_every_marker_in_the_text_matches_a_block():
    document = RichRawDocument(
        source_path="x.docx",
        paragraphs=[P("Cabeçalho ", IMG), P("1. ", IMG, IMG), P("a) ", EQ), P("b) ", IMG)],
    )
    text = document_text(document)

    exercises, preamble = parse_docx_document(document)

    blocks = list(preamble.blocks)
    for exercise in exercises:
        blocks += exercise.statement.blocks
        for alternative in exercise.alternatives:
            blocks += alternative.blocks
    inline = [b for b in blocks if isinstance(b, (ImageBlock, EquationBlock))]

    assert text.count(INLINE_OBJECT_PLACEHOLDER) == len(inline) == 5




def test_json_marks_an_image_with_its_own_block_type():
    payload = document_to_dict(run_file(IMAGE_FIXTURE))
    first = payload["exercises"][0]

    assert [b["type"] for b in first["statement"]["blocks"]] == ["text", "image", "text"]
    assert first["statement"]["blocks"][1] == {
        "type": "image",
        "image": "word/media/image1.png",
        "content_type": "image/png",
        "width_emu": 12700,
        "height_emu": 12700,
    }
    assert [b["type"] for b in first["alternatives"][0]["blocks"]] == ["image"]


def test_json_tells_image_apart_from_equation():
    payload = document_to_dict(run_file(IMAGE_FIXTURE))
    types = [b["type"] for b in payload["exercises"][1]["statement"]["blocks"]]

    assert types == ["text", "image", "text", "equation", "text"]


def test_json_carries_the_image_issue_and_the_lowered_confidence():
    payload = document_to_dict(run_file(IMAGE_FIXTURE))

    assert payload["exercises"][0]["confidence"] == "medium"
    assert any("não é lido como texto" in issue for issue in payload["exercises"][0]["issues"])
    assert payload["exercises"][2]["confidence"] == "high"
    assert payload["exercises"][2]["issues"] == []


def test_json_is_serializable_with_images():
    text = to_json(run_file(IMAGE_FIXTURE))

    assert '"type": "image"' in text
    assert "não é lido como texto" in text




def test_the_view_shows_the_image_placeholder():
    view = build_view(document_to_dict(run_file(IMAGE_FIXTURE)))
    first = view.rows[0]

    assert IMAGE_PLACEHOLDER == "[imagem]"
    assert first.statement.full_text == "Qual é o valor de [imagem] nesse caso?"
    assert [a.full_text for a in first.alternatives] == [
        "[imagem]",
        "2π do total",
        "[imagem] do volume inicial",
    ]
    assert view.preamble_text == "PROVA COM IMAGENS\nObserve a figura [imagem] antes de responder."


def test_the_view_shows_the_image_issue_on_the_row():
    view = build_view(document_to_dict(run_file(IMAGE_FIXTURE)))

    assert "imagens" in view.rows[0].issues_text
    assert view.rows[0].confidence == "medium"
    assert view.rows[2].issues_text == ""


def test_block_text_of_an_image():
    assert block_text({"type": "image"}) == "[imagem]"
    blocks = [{"type": "text", "text": "a "}, {"type": "image"}, {"type": "text", "text": " b"}]
    assert "".join(map(block_text, blocks)) == "a [imagem] b"


def test_count_images():
    payload = document_to_dict(run_file(IMAGE_FIXTURE))

    assert count_images(payload) == 5
    assert count_images(document_to_dict(run_file(FIXTURES / "txt" / "numbered_dot.txt"))) == 0




def test_the_image_fixture_has_the_documented_shape():
    extracted = DocxExtractor(IMAGE_FIXTURE).extract()

    assert [_kinds(p) for p in extracted.paragraphs] == [
        ["PROVA COM IMAGENS"],
        ["Observe a figura ", "img", " antes de responder."],
        [],
        ["1. Qual é o valor de ", "img", " nesse caso?"],
        ["a) ", "img"],
        ["b) 2π do total"],
        ["c) ", "img", " do volume inicial"],
        [],
        ["2. Compare ", "img", " com ", "eq", " e conclua."],
        ["a) São iguais"],
        ["b) São diferentes"],
        [],
        ["3. Questão sem imagem nenhuma."],
        ["a) Verdadeiro"],
        ["b) Falso"],
    ]


def test_the_image_generator_reproduces_the_committed_fixture(tmp_path):
    regenerated = tmp_path / "regerado.docx"
    generate_docx_fixture.build_image_document().save(regenerated)

    assert DocxExtractor(regenerated).extract() .paragraphs == DocxExtractor(IMAGE_FIXTURE).extract().paragraphs




def _media_in_package(path) -> dict:

    with zipfile.ZipFile(path) as package:
        return {
            name: package.read(name)
            for name in package.namelist()
            if name.startswith("word/media/")
        }


def test_extracted_bytes_are_identical_to_the_file_inside_the_docx():
    document = run_file(IMAGE_FIXTURE)
    in_package = _media_in_package(IMAGE_FIXTURE)

    assert set(document.images) == set(in_package)
    for key, image in document.images.items():
        assert image.data == in_package[key]


def test_base64_round_trips_back_to_the_original_bytes():

    payload = document_to_dict(run_file(IMAGE_FIXTURE))
    in_package = _media_in_package(IMAGE_FIXTURE)

    assert payload["images"]
    for key, entry in payload["images"].items():
        assert base64.b64decode(entry["data_base64"]) == in_package[key]
        assert entry["size_bytes"] == len(in_package[key])


def test_the_png_bytes_are_a_real_png():
    document = run_file(IMAGE_FIXTURE)

    png = document.images["word/media/image1.png"]

    assert png.data.startswith(b"\x89PNG\r\n\x1a\n")
    assert png.content_type == "image/png"




def test_content_type_comes_from_the_package_not_from_a_guess():

    document = run_file(IMAGE_FIXTURE)

    assert document.images["word/media/image1.png"].content_type == "image/png"
    assert document.images["word/media/image2.gif"].content_type == "image/gif"
    assert document.images["word/media/image2.gif"].data.startswith(b"GIF89a")


def test_the_declared_content_type_is_the_one_in_content_types_xml():

    with zipfile.ZipFile(IMAGE_FIXTURE) as package:
        content_types = package.read("[Content_Types].xml").decode("utf-8")

    document = run_file(IMAGE_FIXTURE)

    for image in document.images.values():
        extension = image.part_name.rsplit(".", 1)[-1]
        assert f'Extension="{extension}" ContentType="{image.content_type}"' in content_types




def test_one_entry_per_physical_file_not_per_reference():

    payload = document_to_dict(run_file(IMAGE_FIXTURE))

    assert count_images(payload) == 5
    assert len(payload["images"]) == 2
    assert len(_media_in_package(IMAGE_FIXTURE)) == 2


def test_two_alternatives_sharing_an_image_point_to_the_same_entry():

    exercise = run_file(IMAGE_FIXTURE).exercises[0]
    a, _, c = exercise.alternatives

    assert a.blocks[0].image == c.blocks[0].image == "word/media/image1.png"
    assert len(run_file(IMAGE_FIXTURE).images) == 2


def test_different_relationship_ids_to_the_same_part_are_not_duplicated():

    with zipfile.ZipFile(IMAGE_FIXTURE) as package:
        rels = package.read("word/_rels/document.xml.rels").decode("utf-8")
    pointing_to_png = re.findall(r'Id="([^"]+)"[^>]*Target="media/image1\.png"', rels)

    assert len(pointing_to_png) >= 2
    assert len(set(pointing_to_png)) == len(pointing_to_png)
    assert len(run_file(IMAGE_FIXTURE).images) == 2


def test_the_bytes_appear_only_once_in_the_json():

    text = to_json(run_file(IMAGE_FIXTURE))
    png = base64.b64encode(_media_in_package(IMAGE_FIXTURE)["word/media/image1.png"]).decode()

    assert text.count(png) == 1




def test_display_size_comes_from_wp_extent_in_emu(tmp_path):

    from docx.shared import Emu

    largura, altura = 914400, 457200

    def build(document):
        paragraph = document.add_paragraph()
        paragraph.add_run().add_picture(io.BytesIO(PNG), width=Emu(largura), height=Emu(altura))

    run = _extract(build, tmp_path).paragraphs[0].runs[0]

    assert (run.width_emu, run.height_emu) == (largura, altura)


def test_the_same_image_can_be_shown_at_two_sizes(tmp_path):
    from docx.shared import Emu

    def build(document):
        paragraph = document.add_paragraph()
        paragraph.add_run().add_picture(io.BytesIO(PNG), width=Emu(914400))
        paragraph.add_run().add_picture(io.BytesIO(PNG), width=Emu(457200))

    extracted = _extract(build, tmp_path)
    grande, pequena = extracted.paragraphs[0].runs

    assert grande.image == pequena.image
    assert grande.width_emu == 914400
    assert pequena.width_emu == 457200
    assert len(extracted.images) == 1


def test_display_size_reaches_the_json(tmp_path):
    from docx.shared import Emu

    def build(document):
        document.add_paragraph("1. Veja:")
        document.add_paragraph().add_run().add_picture(io.BytesIO(PNG), width=Emu(914400))
        document.add_paragraph("a) x")
        document.add_paragraph("b) y")

    path = tmp_path / "tamanho.docx"
    build_document = docx.Document()
    build(build_document)
    build_document.save(path)

    block = document_to_dict(run_file(path))["exercises"][0]["statement"]["blocks"][-1]

    assert block["width_emu"] == 914400
    assert block["height_emu"] is not None




def test_a_txt_document_has_an_empty_image_collection():
    document = run_file(FIXTURES / "txt" / "prova_completa_dot.txt")

    assert document.images == {}
    assert document_to_dict(document)["images"] == {}


def test_the_json_schema_is_the_same_for_txt_and_docx():

    from_txt = document_to_dict(run_file(FIXTURES / "txt" / "prova_completa_dot.txt"))
    from_docx = document_to_dict(run_file(IMAGE_FIXTURE))

    assert set(from_txt) == set(from_docx)
    assert "images" in from_txt




def test_a_drawing_without_an_image_part_still_marks_the_position(tmp_path):

    def build(document):
        paragraph = document.add_paragraph()
        paragraph.add_run("antes ")
        sem_imagem = paragraph.add_run()
        sem_imagem._r.append(
            parse_xml(
                f'<w:drawing {nsdecls("w", "wp")}><wp:inline>'
                '<wp:extent cx="100" cy="200"/></wp:inline></w:drawing>'
            )
        )

    run = _extract(build, tmp_path).paragraphs[0].runs[1]

    assert isinstance(run, ImageRun)
    assert run.image is None and run.content_type is None
    assert (run.width_emu, run.height_emu) == (100, 200)


def test_a_broken_relationship_does_not_crash_the_extraction(tmp_path):

    def build(document):
        paragraph = document.add_paragraph()
        holder = paragraph.add_run()
        _picture(holder)
        blip = holder._r.find(
            f".//{{http://schemas.openxmlformats.org/drawingml/2006/main}}blip"
        )
        blip.set(
            "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed",
            "rIdInexistente",
        )

    extracted = _extract(build, tmp_path)
    run = extracted.paragraphs[0].runs[0]

    assert isinstance(run, ImageRun)
    assert run.image is None
    assert extracted.images == {}


def test_an_unresolved_image_is_still_flagged_in_the_exercise():
    exercises, _ = _parse(P("1. Veja ", ImageRun(), "?"), P("a) x"), P("b) y"))

    assert exercises[0].confidence == Confidence.MEDIUM
    assert any("contém" in issue and "imagem" in issue for issue in exercises[0].issues)




def test_an_image_nested_in_alternate_content_keeps_its_place_in_the_run(tmp_path):

    def build(document):
        paragraph = document.add_paragraph()
        run = paragraph.add_run("antes ")
        holder = paragraph.add_run()
        _picture(holder)
        drawing = holder._r.find(
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}drawing"
        )
        holder._r.remove(drawing)
        wrapper = parse_xml(
            '<mc:AlternateContent '
            'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
            f'{nsdecls("w")}><mc:Choice mc:Requires="wps"/></mc:AlternateContent>'
        )
        wrapper[0].append(drawing)
        holder._r.getparent().remove(holder._r)
        run._r.append(wrapper)
        run.add_text(" depois")

    kinds = _kinds(_extract(build, tmp_path).paragraphs[0])

    assert kinds == ["antes ", "img", " depois"]




def test_known_limitation_a_docx_with_an_adobe_jpeg_is_read_but_breaks_the_writer(tmp_path):

    pil = pytest.importorskip("PIL.Image")
    from docx.image.exceptions import UnrecognizedImageError

    from exercise_formatter.output.docx_writer import write_docx

    buffer = io.BytesIO()
    pil.new("L", (40, 20), 128).save(buffer, "JPEG")
    jfif = buffer.getvalue()
    app0_end = 4 + int.from_bytes(jfif[4:6], "big")
    adobe = jfif[:2] + b"\xff\xee\x00\x0eAdobe\x00\x64\x00\x00\x00\x00\x00" + jfif[app0_end:]

    document = docx.Document()
    document.add_paragraph("1. Observe a figura:")
    document.add_picture(io.BytesIO(jfif))
    document.add_paragraph("a) Sim")
    document.add_paragraph("b) Não")
    document.save(tmp_path / "base.docx")
    with zipfile.ZipFile(tmp_path / "base.docx") as source, zipfile.ZipFile(tmp_path / "adobe.docx", "w") as target:
        for item in source.infolist():
            data = adobe if item.filename.startswith("word/media/") else source.read(item.filename)
            target.writestr(item, data)

    read = run_file(tmp_path / "adobe.docx")
    assert next(iter(read.images.values())).data[2:4] == b"\xff\xee"
    with pytest.raises(UnrecognizedImageError):
        write_docx(read, tmp_path / "saida.docx")
