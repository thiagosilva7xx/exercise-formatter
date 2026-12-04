from __future__ import annotations

import base64
import json

from exercise_formatter.domain.models import (
    Alternative,
    Block,
    DiscardedElement,
    DocumentImage,
    EquationBlock,
    Exercise,
    ExerciseDocument,
    ImageBlock,
    Preamble,
    Region,
    Section,
    SourcePosition,
    Statement,
    TextBlock,
)


def _position_to_dict(position: SourcePosition) -> dict:
    return {
        "start_offset": position.start_offset,
        "end_offset": position.end_offset,
        "start_line": position.start_line,
        "end_line": position.end_line,
    }


def _block_to_dict(block: Block) -> dict:
    if isinstance(block, TextBlock):
        entry = {
            "type": "text",
            "text": block.text,
            "is_bold": block.is_bold,
            "is_italic": block.is_italic,
            "is_strikethrough": block.is_strikethrough,
            "vertical_align": block.vertical_align.value,
        }
        if block.region is not None:
            entry["region"] = block.region
        return entry
    if isinstance(block, ImageBlock):
        entry = {
            "type": "image",
            "image": block.image,
            "content_type": block.content_type,
            "width_emu": block.width_emu,
            "height_emu": block.height_emu,
        }
        if block.region is not None:
            entry["region"] = block.region
        return entry
    if isinstance(block, EquationBlock):
        return {"type": "equation", "xml": block.xml, "is_display": block.is_display}
    raise TypeError(f"tipo de bloco sem serialização definida: {type(block).__name__}")


def _blocks_to_list(blocks: list[Block]) -> list[dict]:
    return [_block_to_dict(block) for block in blocks]


def _discarded_to_dict(element: DiscardedElement) -> dict:
    entry: dict = {"kind": element.kind.value, "count": len(element.pages) or 1}
    if element.normalized is not None:
        entry["normalized"] = element.normalized
        entry["example"] = element.example
    elif element.example is not None:
        entry["example"] = element.example
    if element.image is not None:
        entry["image"] = element.image
    entry["pages"] = list(element.pages)
    return entry


def _region_to_dict(region: Region) -> dict:
    entry = {
        "kind": region.kind.value,
        "mode": region.mode.value,
        "page": region.page,
        "bbox": list(region.bbox),
        "text": region.text,
        "alt_text": region.alt_text,
        "image": region.image,
        "latex": region.latex,
        "exercise_kind": region.exercise_kind.value if region.exercise_kind else None,
        "possible_table": region.possible_table,
        "unresolved": list(region.unresolved),
        "frame": region.frame.value if region.frame else None,
    }
    if region.fraction is not None:
        entry["fraction"] = list(region.fraction)
        if region.inside is not None:
            entry["inside"] = region.inside
    return entry


def _image_to_dict(image: DocumentImage) -> dict:
    return {
        "content_type": image.content_type,
        "size_bytes": len(image.data),
        "data_base64": base64.b64encode(image.data).decode("ascii"),
    }


def _preamble_to_dict(preamble: Preamble) -> dict:
    return {
        "blocks": _blocks_to_list(preamble.blocks),
        "position": _position_to_dict(preamble.position),
        "issues": preamble.issues,
    }


def _section_to_dict(section: Section) -> dict:
    return {
        "title": section.title,
        "page": section.page,
        "kind": section.kind.value if section.kind else None,
        "blocks": _blocks_to_list(section.blocks),
        "position": _position_to_dict(section.position),
        "issues": section.issues,
    }


def _statement_to_dict(statement: Statement) -> dict:
    return {
        "blocks": _blocks_to_list(statement.blocks),
        "position": _position_to_dict(statement.position),
    }


def _alternative_to_dict(alternative: Alternative) -> dict:
    return {
        "label": alternative.label,
        "blocks": _blocks_to_list(alternative.blocks),
        "position": _position_to_dict(alternative.position),
    }


def _exercise_to_dict(exercise: Exercise) -> dict:
    return {
        "identifier": exercise.identifier,
        "exercise_type": exercise.exercise_type.value,
        "kind": exercise.kind.value,
        "confidence": exercise.confidence.value,
        "issues": exercise.issues,
        "statement": _statement_to_dict(exercise.statement),
        "alternatives": [_alternative_to_dict(a) for a in exercise.alternatives],
        "position": _position_to_dict(exercise.position),
        "raw_text": exercise.raw_text,
    }


def document_to_dict(document: ExerciseDocument) -> dict:
    return {
        "source_path": document.source_path,
        "source_format": document.source_format,
        "exercise_count": len(document.exercises),
        "preamble": _preamble_to_dict(document.preamble) if document.preamble else None,
        "sections": [_section_to_dict(s) for s in document.sections],
        "exercises": [_exercise_to_dict(e) for e in document.exercises],
        "discarded_page_elements": [_discarded_to_dict(d) for d in document.discarded],
        "regions": {key: _region_to_dict(region) for key, region in document.regions.items()},
        "images": {key: _image_to_dict(image) for key, image in document.images.items()},
    }


def to_json(document: ExerciseDocument, indent: int = 2) -> str:
    return json.dumps(document_to_dict(document), ensure_ascii=False, indent=indent)
