#!/usr/bin/env python3
"""Lay out custom name words as connected Scrabble-style tiles for an ornament."""

from __future__ import annotations

import argparse
from io import BytesIO
import math
from pathlib import Path
from typing import Callable, Iterable, Sequence
from zipfile import BadZipFile, ZipFile

from fontTools.pens.basePen import BasePen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont, TTLibError

Coord = tuple[int, int]
Direction = tuple[int, int]
Board = dict[Coord, str]
Point = tuple[float, float]
Edge = tuple[Point, Point]
Glyphs = dict[str, list[list[Point]]]

ORNAMENT_DIAMETER_MM = 120.0
FRAME_WIDTH_MM = 5.0
TILE_SIZE_MM = 8.1
TILE_SQUARE_GAP_MM = 1.0
INNER_RADIUS_MM = ORNAMENT_DIAMETER_MM / 2 - FRAME_WIDTH_MM
DEFAULT_FONT_PATH = Path(__file__).resolve().parents[1] / "scrabbles.zip"
CURVE_TOLERANCE_MM = 0.005
PAW_SYMBOL = "*"


def _flatten_curve(points: list[Point], tolerance: float) -> list[Point]:
    first, last = points[0], points[-1]
    dx, dy = last[0] - first[0], last[1] - first[1]
    length_squared = dx * dx + dy * dy

    def distance(point: Point) -> float:
        t = (
            max(0.0, min(1.0, ((point[0] - first[0]) * dx + (point[1] - first[1]) * dy) / length_squared))
            if length_squared else 0.0
        )
        return math.hypot(point[0] - first[0] - t * dx, point[1] - first[1] - t * dy)

    if all(distance(point) <= tolerance for point in points[1:-1]):
        return [last]
    levels = [points]
    while len(levels[-1]) > 1:
        levels.append([
            ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            for a, b in zip(levels[-1], levels[-1][1:])
        ])
    left = [level[0] for level in levels]
    right = [level[-1] for level in reversed(levels)]
    return _flatten_curve(left, tolerance) + _flatten_curve(right, tolerance)


class _OutlinePen(BasePen):
    def __init__(self, glyph_set, tolerance: float) -> None:
        super().__init__(glyph_set)
        self.tolerance = tolerance
        self.contours: list[list[Point]] = []
        self.current: list[Point] = []

    def _moveTo(self, point: Point) -> None:
        self.current = [point]

    def _lineTo(self, point: Point) -> None:
        self.current.append(point)

    def _qCurveToOne(self, control: Point, end: Point) -> None:
        self.current.extend(_flatten_curve([self.current[-1], control, end], self.tolerance))

    def _curveToOne(self, first: Point, second: Point, end: Point) -> None:
        self.current.extend(_flatten_curve([self.current[-1], first, second, end], self.tolerance))

    def _closePath(self) -> None:
        if self.current[-1] == self.current[0]:
            self.current.pop()
        if len(self.current) >= 3:
            self.contours.append(self.current)
        self.current = []

    def _endPath(self) -> None:
        raise ValueError("Font contains an open glyph contour")


def load_font_glyphs(path: Path) -> Glyphs:
    try:
        if path.suffix.lower() == ".zip":
            with ZipFile(path) as archive:
                entries = [
                    name for name in archive.namelist()
                    if name.lower().endswith((".ttf", ".otf"))
                ]
                if len(entries) != 1:
                    raise ValueError("Font ZIP must contain exactly one TTF or OTF font")
                font_bytes = archive.read(entries[0])
        else:
            font_bytes = path.read_bytes()
        font = TTFont(BytesIO(font_bytes))
    except (OSError, BadZipFile, TTLibError) as exc:
        raise ValueError(f"Cannot read font {path}: {exc}") from exc

    with font:
        cmap = font.getBestCmap()
        if cmap is None or any(ord(letter) not in cmap for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
            raise ValueError("Font must contain all uppercase letters A-Z")
        glyph_set = font.getGlyphSet()
        bounds_pen = BoundsPen(glyph_set)
        glyph_set[cmap[ord("A")]].draw(bounds_pen)
        if bounds_pen.bounds is None:
            raise ValueError("Font has no outline for A")
        reference = bounds_pen.bounds
        width, height = reference[2] - reference[0], reference[3] - reference[1]
        if width <= 0 or height <= 0:
            raise ValueError("Font has invalid tile bounds")
        square_size = TILE_SIZE_MM - TILE_SQUARE_GAP_MM
        scale_x, scale_y = square_size / width, square_size / height
        center_x, center_y = (reference[0] + reference[2]) / 2, (reference[1] + reference[3]) / 2
        glyphs: Glyphs = {}
        for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            glyph = glyph_set[cmap[ord(letter)]]
            pen = _OutlinePen(glyph_set, CURVE_TOLERANCE_MM / max(scale_x, scale_y))
            glyph.draw(pen)
            contours: list[list[Point]] = []
            seen: set[tuple[Point, ...]] = set()
            for contour in pen.contours:
                transformed = [
                    (round((x - center_x) * scale_x, 4), round((y - center_y) * scale_y, 4))
                    for x, y in contour
                ]
                # Remove duplicate contours regardless of start vertex or winding.
                rotations = [
                    tuple(sequence[index:] + sequence[:index])
                    for sequence in (transformed, list(reversed(transformed)))
                    for index in range(len(sequence))
                ]
                key = min(rotations)
                if key not in seen:
                    seen.add(key)
                    contours.append(transformed)
            if not contours:
                raise ValueError(f"Font has no closed outlines for {letter}")
            glyphs[letter] = contours
        return glyphs


def _paw_glyph(glyphs: Glyphs) -> list[list[Point]]:
    square_size = TILE_SIZE_MM - TILE_SQUARE_GAP_MM
    borders = [
        contour for contour in glyphs["A"]
        if max(x for x, _ in contour) - min(x for x, _ in contour) > square_size * 0.8
        and max(y for _, y in contour) - min(y for _, y in contour) > square_size * 0.8
    ]
    if len(borders) != 2:
        raise ValueError("Font must supply two tile-border contours for the paw tile")
    contours = list(borders)
    for center_x, center_y, radius_x, radius_y in (
        (0.0, -1.0, 1.55, 1.1),
        (-1.9, 0.6, 0.6, 0.8),
        (-0.7, 1.65, 0.6, 0.8),
        (0.7, 1.65, 0.6, 0.8),
        (1.9, 0.6, 0.6, 0.8),
    ):
        contours.append([
            (
                round(center_x + radius_x * math.cos(index * math.tau / 64), 4),
                round(center_y + radius_y * math.sin(index * math.tau / 64), 4),
            )
            for index in range(64)
        ])
    return contours


def _glyph_contours(board: Board, glyphs: Glyphs) -> Iterable[list[list[Point]]]:
    if PAW_SYMBOL in board.values():
        glyphs = {**glyphs, PAW_SYMBOL: _paw_glyph(glyphs)}
    for (column, row), letter in sorted(board.items(), key=lambda item: (item[0][1], item[0][0])):
        yield [
            [(x + column * TILE_SIZE_MM, y - row * TILE_SIZE_MM) for x, y in contour]
            for contour in glyphs[letter]
        ]


def normalize_words(
    words: Iterable[str], label: str, minimum_length: int = 2
) -> list[str]:
    normalized: list[str] = []
    for line_number, raw_word in enumerate(words, start=1):
        word = raw_word.strip().upper()
        if not word or word.startswith("#"):
            continue
        if not word.isascii() or not word.isalpha():
            raise ValueError(
                f"{label} line {line_number} must contain only letters A-Z: {raw_word!r}"
            )
        if len(word) < minimum_length:
            raise ValueError(
                f"{label} line {line_number} must be at least {minimum_length} letter(s)"
            )
        normalized.append(word)
    return normalized


def load_dictionary(path: Path) -> set[str]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise ValueError(f"Cannot read dictionary file {path}: {exc}") from exc
    dictionary = set(normalize_words(lines, f"Dictionary {path}", minimum_length=1))
    if not dictionary:
        raise ValueError(f"Dictionary file {path} contains no words")
    return dictionary


def _fits_opening(cells: Iterable[Coord]) -> bool:
    half_tile = TILE_SIZE_MM / 2
    for column, row in cells:
        center_x = column * TILE_SIZE_MM
        center_y = -row * TILE_SIZE_MM
        for dx in (-half_tile, half_tile):
            for dy in (-half_tile, half_tile):
                if math.hypot(center_x + dx, center_y + dy) > INNER_RADIUS_MM + 1e-9:
                    return False
    return True


def _best_fit_translation(
    board: Board, fits_opening: Callable[[Iterable[Coord]], bool] = _fits_opening
) -> Board | None:
    if not board:
        return None

    half_tile = TILE_SIZE_MM / 2
    min_center = -INNER_RADIUS_MM + half_tile
    max_center = INNER_RADIUS_MM - half_tile
    columns = [column for column, _ in board]
    rows = [row for _, row in board]
    min_column, max_column = min(columns), max(columns)
    min_row, max_row = min(rows), max(rows)
    min_column_shift = math.ceil(
        (min_center - min_column * TILE_SIZE_MM) / TILE_SIZE_MM - 1e-9
    )
    max_column_shift = math.floor(
        (max_center - max_column * TILE_SIZE_MM) / TILE_SIZE_MM + 1e-9
    )
    min_row_shift = math.ceil(
        -min_row - max_center / TILE_SIZE_MM - 1e-9
    )
    max_row_shift = math.floor(
        -max_row - min_center / TILE_SIZE_MM + 1e-9
    )

    best: tuple[tuple[float, int, int, int], Board] | None = None
    for column_shift in range(min_column_shift, max_column_shift + 1):
        for row_shift in range(min_row_shift, max_row_shift + 1):
            shifted = {
                    (column + column_shift, row + row_shift): letter
                    for (column, row), letter in board.items()
            }
            if not fits_opening(shifted):
                    continue

            max_radius_squared = max(
                    (column * TILE_SIZE_MM + dx) ** 2
                    + (-row * TILE_SIZE_MM + dy) ** 2
                    for column, row in shifted
                    for dx in (-half_tile, half_tile)
                    for dy in (-half_tile, half_tile)
            )
            rank = (
                    max_radius_squared,
                    abs(column_shift) + abs(row_shift),
                    row_shift,
                    column_shift,
            )
            if best is None or rank < best[0]:
                    best = (rank, shifted)
    return None if best is None else best[1]


def _word_at(board: Board, start: Coord, direction: Direction) -> str:
    dx, dy = direction
    x, y = start
    while (x - dx, y - dy) in board:
        x -= dx
        y -= dy

    letters: list[str] = []
    while (x, y) in board:
        letters.append(board[(x, y)])
        x += dx
        y += dy
    return "".join(letters)


def _has_corner_contacts(board: Board) -> bool:
    return any(
        (column + dx, row + 1) in board
        and (column + dx, row) not in board
        and (column, row + 1) not in board
        for column, row in board
        for dx in (-1, 1)
    )


def _try_place(
    word: str,
    board: Board,
    start: Coord,
    direction: Direction,
    dictionary: set[str],
    allowed_names: set[str],
    fits_opening: Callable[[Iterable[Coord]], bool] = _fits_opening,
) -> tuple[Board, int] | None:
    dx, dy = direction
    end = (start[0] + (len(word) - 1) * dx, start[1] + (len(word) - 1) * dy)
    if (start[0] - dx, start[1] - dy) in board:
        return None
    if (end[0] + dx, end[1] + dy) in board:
        return None

    candidate = board.copy()
    new_cells: list[Coord] = []
    overlaps = 0
    for index, letter in enumerate(word):
        cell = (start[0] + index * dx, start[1] + index * dy)
        existing = board.get(cell)
        if existing is not None:
            if existing != letter:
                return None
            overlaps += 1
        else:
            candidate[cell] = letter
            new_cells.append(cell)

    if not new_cells or _best_fit_translation(candidate, fits_opening) is None:
        return None

    connected = any(
        neighbor in board
        for column, row in new_cells
        for neighbor in (
            (column - 1, row),
            (column + 1, row),
            (column, row - 1),
            (column, row + 1),
        )
    )
    if not overlaps and not connected:
        return None

    cross_direction = (0, 1) if direction == (1, 0) else (1, 0)
    for cell in new_cells:
        cross_word = _word_at(candidate, cell, cross_direction)
        if (
            len(cross_word) > 1
            and cross_word not in dictionary
            and cross_word not in allowed_names
        ):
            return None

    return candidate, overlaps


def _candidate_starts(word: str, board: Board, direction: Direction) -> set[Coord]:
    dx, dy = direction
    side_direction = (dy, dx)
    starts: set[Coord] = set()
    for (column, row), existing_letter in sorted(board.items()):
        for index, letter in enumerate(word):
            if letter == existing_letter:
                starts.add((column - index * dx, row - index * dy))
            for side in (-1, 1):
                adjacent = (
                    column + side * side_direction[0],
                    row + side * side_direction[1],
                )
                starts.add((adjacent[0] - index * dx, adjacent[1] - index * dy))
    return starts


def _placement_rank(
    board: Board,
    candidate: Board,
    overlaps: int,
    direction: Direction,
    start: Coord,
) -> tuple[int, int, int, int, int, int, int]:
    columns = [column for column, _ in candidate]
    rows = [row for _, row in candidate]
    area = (max(columns) - min(columns) + 1) * (max(rows) - min(rows) + 1)
    new_distance = sum(
        abs(column) + abs(row)
        for column, row in candidate.keys() - board.keys()
    )
    dx, dy = direction
    return (-overlaps, area, new_distance, dy, dx, start[1], start[0])


def _boards_with_paw(board: Board, name: str) -> Iterable[Board]:
    for start in sorted(board):
        for dx, dy in ((1, 0), (0, 1)):
            if (start[0] - dx, start[1] - dy) in board:
                continue
            if _word_at(board, start, (dx, dy)) != name:
                continue
            end = (start[0] + (len(name) - 1) * dx, start[1] + (len(name) - 1) * dy)
            paw_cell = (end[0] + dx, end[1] + dy)
            if paw_cell in board:
                continue
            if any(
                neighbor in board and neighbor != end
                for neighbor in (
                    (paw_cell[0] - 1, paw_cell[1]),
                    (paw_cell[0] + 1, paw_cell[1]),
                    (paw_cell[0], paw_cell[1] - 1),
                    (paw_cell[0], paw_cell[1] + 1),
                )
            ):
                continue
            yield {**board, paw_cell: PAW_SYMBOL}


def layout_names(
    names: Sequence[str],
    dictionary: set[str],
    paw_after: str | None = None,
    fits_opening: Callable[[Iterable[Coord]], bool] = _fits_opening,
) -> Board:
    names = normalize_words(names, "Names")
    dictionary = {word.upper() for word in dictionary}
    if not names:
        raise ValueError("Provide at least one name")
    if paw_after is not None:
        paw_after = paw_after.strip().upper()
        if paw_after not in names:
            raise ValueError("--paw-after must match a supplied name")

    allowed_names = set(names)
    first_index = max(range(len(names)), key=lambda index: (len(names[index]), -index))
    first_word = names[first_index]
    first_start = (-(len(first_word) // 2), 0)
    board = {
        (first_start[0] + index, 0): letter
        for index, letter in enumerate(first_word)
    }
    if not fits_opening(board):
        raise ValueError(
            f"{first_word!r} does not fit inside the {INNER_RADIUS_MM * 2:g} mm frame opening"
        )

    remaining = tuple(index for index in range(len(names)) if index != first_index)
    failed_states: set[tuple[tuple[int, ...], tuple[tuple[Coord, str], ...]]] = set()

    def search(current: Board, to_place: tuple[int, ...]) -> Board | None:
        if not to_place:
            candidates = _boards_with_paw(current, paw_after) if paw_after else (current,)
            for candidate in candidates:
                if _has_corner_contacts(candidate):
                    continue
                fitted = _best_fit_translation(candidate, fits_opening)
                if fitted is not None:
                    return fitted
            return None

        state = (to_place, tuple(sorted(current.items())))
        if state in failed_states:
            return None

        choices: list[
            tuple[
                int,
                int,
                int,
                list[tuple[tuple[int, int, int, int, int, int, int], Board]],
            ]
        ] = []
        for name_index in to_place:
            word = names[name_index]
            placements: list[
                tuple[tuple[int, int, int, int, int, int, int], Board]
            ] = []
            seen: set[tuple[Coord, Direction]] = set()
            for direction in ((1, 0), (0, 1)):
                for start in _candidate_starts(word, current, direction):
                    identity = (start, direction)
                    if identity in seen:
                        continue
                    seen.add(identity)
                    result = _try_place(
                        word,
                        current,
                        start,
                        direction,
                        dictionary,
                        allowed_names,
                        fits_opening,
                    )
                    if result is None:
                        continue
                    candidate, overlaps = result
                    placements.append(
                        (
                            _placement_rank(current, candidate, overlaps, direction, start),
                            candidate,
                        )
                    )
            if not placements:
                failed_states.add(state)
                return None
            placements.sort(key=lambda item: item[0])
            choices.append((len(placements), -len(word), name_index, placements))

        _, _, selected_index, placements = min(choices, key=lambda item: item[:3])
        next_to_place = tuple(index for index in to_place if index != selected_index)
        for _, candidate in placements:
            result = search(candidate, next_to_place)
            if result is not None:
                return result

        failed_states.add(state)
        return None

    result = search(board, remaining)
    if result is None:
        raise ValueError(
            "No legal layout fits all names inside the frame opening. "
            "Try fewer or shorter names, or a different dictionary."
        )
    return result


def _ordered_edge(first: Point, second: Point) -> Edge:
    return tuple(sorted((first, second)))


def _cut_edges(board: Board) -> list[Edge]:
    half_tile = TILE_SIZE_MM / 2
    rectangles = [
        (
            round(column * TILE_SIZE_MM - half_tile, 4),
            round(column * TILE_SIZE_MM + half_tile, 4),
            round(-row * TILE_SIZE_MM - half_tile, 4),
            round(-row * TILE_SIZE_MM + half_tile, 4),
        )
        for column, row in board
    ]
    x_coordinates = sorted({x for x0, x1, _, _ in rectangles for x in (x0, x1)})
    y_coordinates = sorted({y for _, _, y0, y1 in rectangles for y in (y0, y1)})
    occupied: set[tuple[int, int]] = set()
    for x_index, (x0, x1) in enumerate(zip(x_coordinates, x_coordinates[1:])):
        center_x = (x0 + x1) / 2
        for y_index, (y0, y1) in enumerate(zip(y_coordinates, y_coordinates[1:])):
            center_y = (y0 + y1) / 2
            if any(
                rect_x0 < center_x < rect_x1 and rect_y0 < center_y < rect_y1
                for rect_x0, rect_x1, rect_y0, rect_y1 in rectangles
            ):
                occupied.add((x_index, y_index))

    edges: set[Edge] = set()
    for x_index, y_index in occupied:
        x0, x1 = x_coordinates[x_index : x_index + 2]
        y0, y1 = y_coordinates[y_index : y_index + 2]
        if (x_index - 1, y_index) not in occupied:
            edges.add(_ordered_edge((x0, y0), (x0, y1)))
        if (x_index + 1, y_index) not in occupied:
            edges.add(_ordered_edge((x1, y0), (x1, y1)))
        if (x_index, y_index - 1) not in occupied:
            edges.add(_ordered_edge((x0, y0), (x1, y0)))
        if (x_index, y_index + 1) not in occupied:
            edges.add(_ordered_edge((x0, y1), (x1, y1)))
    return sorted(edges)


def _svg_point(point: Point) -> Point:
    return ORNAMENT_DIAMETER_MM / 2 + point[0], ORNAMENT_DIAMETER_MM / 2 - point[1]


def render_svg(board: Board, glyphs: Glyphs) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{ORNAMENT_DIAMETER_MM:g}mm" '
            f'height="{ORNAMENT_DIAMETER_MM:g}mm" '
            f'viewBox="0 0 {ORNAMENT_DIAMETER_MM:g} {ORNAMENT_DIAMETER_MM:g}">'
        ),
        "  <title>Scrabble-style name tiles</title>",
        '  <g id="CUT" fill="none" stroke="#ff0000" stroke-width="0.18">',
    ]
    for first, second in _cut_edges(board):
        x1, y1 = _svg_point(first)
        x2, y2 = _svg_point(second)
        lines.append(
            f'    <line x1="{x1:.4f}" y1="{y1:.4f}" x2="{x2:.4f}" y2="{y2:.4f}"/>'
        )
    lines.extend(
        (
            "  </g>",
            '  <g id="ENGRAVE" fill="#000000" fill-rule="evenodd">',
        )
    )
    for contours in _glyph_contours(board, glyphs):
        commands: list[str] = []
        for contour in contours:
            for index, point in enumerate(contour):
                x, y = _svg_point(point)
                commands.append(f'{"M" if index == 0 else "L"} {x:.4f},{y:.4f}')
            commands.append("Z")
        lines.append(f'    <path d="{" ".join(commands)}"/>')
    lines.extend(("  </g>", "</svg>", ""))
    return "\n".join(lines)


def _dxf_number(value: float) -> str:
    return f"{value:.4f}"


def render_dxf(board: Board, glyphs: Glyphs) -> str:
    pairs = [
        "0",
        "SECTION",
        "2",
        "HEADER",
        "9",
        "$ACADVER",
        "1",
        "AC1009",
        "9",
        "$MEASUREMENT",
        "70",
        "1",
        "9",
        "$LUNITS",
        "70",
        "2",
        "9",
        "$LUPREC",
        "70",
        "4",
        "9",
        "$EXTMIN",
        "10",
        _dxf_number(-ORNAMENT_DIAMETER_MM / 2),
        "20",
        _dxf_number(-ORNAMENT_DIAMETER_MM / 2),
        "30",
        "0.0",
        "9",
        "$EXTMAX",
        "10",
        _dxf_number(ORNAMENT_DIAMETER_MM / 2),
        "20",
        _dxf_number(ORNAMENT_DIAMETER_MM / 2),
        "30",
        "0.0",
        "0",
        "ENDSEC",
        "0",
        "SECTION",
        "2",
        "TABLES",
        "0",
        "TABLE",
        "2",
        "LTYPE",
        "70",
        "1",
        "0",
        "LTYPE",
        "2",
        "CONTINUOUS",
        "70",
        "0",
        "3",
        "Solid line",
        "72",
        "65",
        "73",
        "0",
        "40",
        "0.0",
        "0",
        "ENDTAB",
        "0",
        "TABLE",
        "2",
        "LAYER",
        "70",
        "3",
        "0",
        "LAYER",
        "2",
        "0",
        "70",
        "0",
        "62",
        "7",
        "6",
        "CONTINUOUS",
        "0",
        "LAYER",
        "2",
        "CUT",
        "70",
        "0",
        "62",
        "1",
        "6",
        "CONTINUOUS",
        "0",
        "LAYER",
        "2",
        "ENGRAVE",
        "70",
        "0",
        "62",
        "7",
        "6",
        "CONTINUOUS",
        "0",
        "ENDTAB",
        "0",
        "ENDSEC",
        "0",
        "SECTION",
        "2",
        "ENTITIES",
    ]

    for layer, edges in (("CUT", _cut_edges(board)),):
        for first, second in edges:
            pairs.extend(
                (
                    "0",
                    "LINE",
                    "8",
                    layer,
                    "10",
                    _dxf_number(first[0]),
                    "20",
                    _dxf_number(first[1]),
                    "30",
                    "0.0",
                    "11",
                    _dxf_number(second[0]),
                    "21",
                    _dxf_number(second[1]),
                    "31",
                    "0.0",
                )
            )

    for contours in _glyph_contours(board, glyphs):
        for contour in contours:
            pairs.extend((
                "0", "POLYLINE", "8", "ENGRAVE", "66", "1",
                "10", "0.0", "20", "0.0", "30", "0.0", "70", "1",
            ))
            for x, y in contour:
                pairs.extend((
                    "0", "VERTEX", "8", "ENGRAVE",
                    "10", _dxf_number(x), "20", _dxf_number(y), "30", "0.0",
                ))
            pairs.extend(("0", "SEQEND", "8", "ENGRAVE"))

    pairs.extend(("0", "ENDSEC", "0", "EOF", ""))
    return "\n".join(pairs)


def _read_names_file(path: Path) -> list[str]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise ValueError(f"Cannot read names file {path}: {exc}") from exc
    return normalize_words(lines, f"Names file {path}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create a legal connected Scrabble-style name layout as SVG and DXF."
    )
    parser.add_argument(
        "names",
        nargs="*",
        help="name words using A-Z only; use --names-file for one name per line",
    )
    parser.add_argument(
        "--names-file",
        type=Path,
        help="UTF-8 text file with one name word per line",
    )
    parser.add_argument(
        "--dictionary",
        type=Path,
        required=True,
        help="UTF-8 Scrabble word list, one A-Z word per line",
    )
    parser.add_argument(
        "--paw-after",
        help="attach a decorative dog paw tile immediately after this name",
    )
    parser.add_argument(
        "--font",
        type=Path,
        default=DEFAULT_FONT_PATH,
        help="Scrabbles TTF/OTF or ZIP containing one font (default: repository scrabbles.zip)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("ornament-names"),
        help="output file prefix (default: ornament-names)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.names_file is not None and args.names:
        parser.error("provide names either as positional arguments or with --names-file, not both")
    if args.names_file is None and not args.names:
        parser.error("provide names as positional arguments or with --names-file")

    try:
        names = _read_names_file(args.names_file) if args.names_file else normalize_words(
            args.names, "Names"
        )
        dictionary = load_dictionary(args.dictionary)
        board = layout_names(names, dictionary, args.paw_after)
        glyphs = load_font_glyphs(args.font)
        svg = render_svg(board, glyphs)
        dxf = render_dxf(board, glyphs)
    except ValueError as exc:
        parser.error(str(exc))

    svg_path = args.output.with_suffix(".svg")
    dxf_path = args.output.with_suffix(".dxf")
    svg_path.write_text(svg, encoding="utf-8", newline="\n")
    dxf_path.write_text(dxf, encoding="ascii", newline="\n")
    print(f"Wrote {svg_path} and {dxf_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
