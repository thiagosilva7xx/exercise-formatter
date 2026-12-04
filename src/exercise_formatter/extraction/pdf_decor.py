from __future__ import annotations

BACKGROUND_AREA = 0.85
BACKGROUND_SIDE = 0.90
FRAME_MIN_LINES = 2
FRAME_MIN_WHITE = 0.90
FRAME_NEAR_WHITE = 235
FRAME_INSET = 0.10
FRAME_MIN_VISIBLE = 0.10
FRAME_MAX_SHARE = 0.60
PROBE_DPI = 36


def _inside(inner: tuple, outer: tuple) -> bool:
    cx, cy = (inner[0] + inner[2]) / 2, (inner[1] + inner[3]) / 2
    return outer[0] <= cx <= outer[2] and outer[1] <= cy <= outer[3]


def covers_page(bbox: tuple, width: float, height: float) -> bool:
    visible_w = max(0.0, min(bbox[2], width) - max(bbox[0], 0.0))
    visible_h = max(0.0, min(bbox[3], height) - max(bbox[1], 0.0))
    return visible_w * visible_h >= BACKGROUND_AREA * width * height or (
        visible_w >= BACKGROUND_SIDE * width and visible_h >= BACKGROUND_SIDE * height
    )


def text_lines_over(blocks: list, image_index: int, bbox: tuple) -> list[tuple]:
    return [
        tuple(line["bbox"])
        for block in blocks[image_index + 1 :]
        if block.get("type") == 0
        for line in block["lines"]
        if _inside(tuple(line["bbox"]), bbox)
    ]


def background_images(blocks: list, width: float, height: float) -> set[int]:
    return {
        index
        for index, block in enumerate(blocks)
        if block.get("type") == 1
        and covers_page(tuple(block["bbox"]), width, height)
        and text_lines_over(blocks, index, tuple(block["bbox"]))
    }


def white_fraction(samples: bytes, width: int, height: int, clip, masks) -> float | None:
    scale_x, scale_y = width / (clip[2] - clip[0]), height / (clip[3] - clip[1])
    covered = [bytearray(width) for _ in range(height)]
    for x0, y0, x1, y1 in masks:
        left, right = max(0, int((x0 - clip[0]) * scale_x)), min(width, int((x1 - clip[0]) * scale_x) + 1)
        if right <= left:
            continue
        for row in range(max(0, int((y0 - clip[1]) * scale_y)), min(height, int((y1 - clip[1]) * scale_y) + 1)):
            covered[row][left:right] = bytes([1]) * (right - left)
    white = visible = 0
    for row in range(height):
        flags, line = covered[row], samples[row * width : (row + 1) * width]
        for column in range(width):
            if not flags[column]:
                visible += 1
                white += line[column] >= FRAME_NEAR_WHITE
    if visible < FRAME_MIN_VISIBLE * width * height:
        return None
    return white / visible


def _intersects(a: tuple, b: tuple) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _area(box: tuple) -> float:
    return max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])


def card_frames(blocks: list, drawings: list, probe, skip: set[int] = frozenset()) -> set[int]:
    found = set()
    for index, block in enumerate(blocks):
        if block.get("type") != 1 or index in skip:
            continue
        bbox = tuple(block["bbox"])
        lines = text_lines_over(blocks, index, bbox)
        if len(lines) < FRAME_MIN_LINES:
            continue
        masks = list(lines)
        masks += [
            tuple(b["bbox"])
            for i, b in enumerate(blocks)
            if b.get("type") == 1 and i != index and i not in skip and _area(tuple(b["bbox"])) < _area(bbox)
        ]
        masks += [
            tuple(d["rect"]) for d in drawings if _intersects(tuple(d["rect"]), bbox) and _area(tuple(d["rect"])) < FRAME_MAX_SHARE * _area(bbox)
        ]
        inset_x, inset_y = FRAME_INSET * (bbox[2] - bbox[0]), FRAME_INSET * (bbox[3] - bbox[1])
        fraction = probe((bbox[0] + inset_x, bbox[1] + inset_y, bbox[2] - inset_x, bbox[3] - inset_y), masks)
        if fraction is not None and fraction >= FRAME_MIN_WHITE:
            found.add(index)
    return found
