from __future__ import annotations

import heapq

OVERLAP_SHARE = 0.5
TOLERANCE = 1.0
MAX_BLOCKS = 600


def _above(upper: tuple, lower: tuple) -> bool:
    if upper[3] > lower[1] + TOLERANCE:
        return False
    overlap = min(upper[2], lower[2]) - max(upper[0], lower[0])
    narrower = min(upper[2] - upper[0], lower[2] - lower[0])
    return narrower > 0 and overlap >= OVERLAP_SHARE * narrower


def reading_order(blocks: list) -> list:
    count = len(blocks)
    if count > MAX_BLOCKS:
        return list(blocks)
    boxes = [tuple(block["bbox"]) for block in blocks]
    waiting = [0] * count
    followers: list[list[int]] = [[] for _ in range(count)]
    for first in range(count):
        for second in range(first + 1, count):
            up, down = _above(boxes[first], boxes[second]), _above(boxes[second], boxes[first])
            if up != down:
                before, after = (first, second) if up else (second, first)
                waiting[after] += 1
                followers[before].append(after)
    ready = [index for index in range(count) if not waiting[index]]
    heapq.heapify(ready)
    placed = [False] * count
    ordered = []
    while len(ordered) < count:
        if not ready:
            index = next(i for i in range(count) if not placed[i])
        else:
            index = heapq.heappop(ready)
            if placed[index]:
                continue
        placed[index] = True
        ordered.append(blocks[index])
        for follower in followers[index]:
            waiting[follower] -= 1
            if not waiting[follower] and not placed[follower]:
                heapq.heappush(ready, follower)
    return ordered
