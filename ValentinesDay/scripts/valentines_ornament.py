"""Generate heart templates and Scrabbles name artwork, in millimeters."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Iterable, Sequence

from shapely.geometry import Point as GeometryPoint, Polygon, box

from scripts import scrabble_names

HOLIDAY_FOLDER = Path(__file__).resolve().parents[1]
HEART_SIZE_MM = 120.0
FRAME_WIDTH_MM = 5.0
HANGING_HOLE_DIAMETER_MM = 5.0


def heart_geometry() -> tuple[Polygon, Polygon, Polygon]:
    curves = (
        [(0.0, 35.0), (30.0, 75.0), (60.0, 60.0), (60.0, 25.0)],
        [(60.0, 25.0), (60.0, 0.0), (25.0, -35.0), (0.0, -60.0)],
        [(0.0, -60.0), (-25.0, -35.0), (-60.0, 0.0), (-60.0, 25.0)],
        [(-60.0, 25.0), (-60.0, 60.0), (-30.0, 75.0), (0.0, 35.0)],
    )
    points = [curves[0][0]]
    for curve in curves:
        points.extend(scrabble_names._flatten_curve(curve, 0.001))
    min_y, max_y = min(y for _, y in points), max(y for _, y in points)
    scale_y = HEART_SIZE_MM / (max_y - min_y)
    outline = Polygon([
        (round(x, 4), round((y - min_y) * scale_y - HEART_SIZE_MM / 2, 4))
        for x, y in points
    ])
    cleft_y = (35.0 - min_y) * scale_y - HEART_SIZE_MM / 2
    hole_center = GeometryPoint(0, cleft_y - 6.0)
    hanger = hole_center.buffer(5.0, quad_segs=64)
    hole = hole_center.buffer(HANGING_HOLE_DIAMETER_MM / 2, quad_segs=64)
    opening = outline.buffer(-FRAME_WIDTH_MM, quad_segs=64).difference(hanger)
    backer = outline.difference(hole)
    frame = backer.difference(opening)
    if not all(isinstance(shape, Polygon) and shape.is_valid for shape in (backer, frame, opening)):
        raise ValueError("Heart geometry must consist of valid connected polygons")
    if not outline.contains(hanger):
        raise ValueError("Hanging support must fit inside the heart")
    return backer, frame, opening


def fits_polygon(cells: Iterable[scrabble_names.Coord], opening: Polygon) -> bool:
    half = scrabble_names.TILE_SIZE_MM / 2
    return all(
        opening.covers(box(
            column * scrabble_names.TILE_SIZE_MM - half,
            -row * scrabble_names.TILE_SIZE_MM - half,
            column * scrabble_names.TILE_SIZE_MM + half,
            -row * scrabble_names.TILE_SIZE_MM + half,
        ))
        for column, row in cells
    )


def render_template(shape: Polygon) -> tuple[str, str]:
    contours = [shape.exterior, *shape.interiors]
    svg_commands: list[str] = []
    dxf_entities: list[str] = []
    for ring in contours:
        points = list(ring.coords)[:-1]
        dxf_entities.extend([
            "0", "POLYLINE", "8", "CUT", "66", "1",
            "10", "0.0", "20", "0.0", "30", "0.0", "70", "1",
        ])
        for index, (x, y) in enumerate(points):
            svg_commands.append(f'{"M" if index == 0 else "L"} {60 + x:.4f},{60 - y:.4f}')
            dxf_entities.extend([
                "0", "VERTEX", "8", "CUT", "10", f"{x:.4f}",
                "20", f"{y:.4f}", "30", "0.0",
            ])
        svg_commands.append("Z")
        dxf_entities.extend(["0", "SEQEND", "8", "CUT"])
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="120mm" height="120mm" viewBox="0 0 120 120">\n'
        f'  <path id="CUT" d="{" ".join(svg_commands)}" fill="none" stroke="#ff0000" stroke-width="0.05"/>\n'
        "</svg>\n"
    )
    empty_dxf = scrabble_names.render_dxf({}, {})
    ending = "0\nENDSEC\n0\nEOF\n"
    if not empty_dxf.endswith(ending):
        raise ValueError("Unexpected DXF entity-section ending")
    dxf = empty_dxf[:-len(ending)] + "\n".join(dxf_entities) + "\n" + ending
    return svg, dxf


def write_templates(folder: Path) -> None:
    backer, frame, _ = heart_geometry()
    for name, shape in (("heart-backer-cut-x1", backer), ("heart-frame-cut-x1", frame)):
        svg, dxf = render_template(shape)
        (folder / f"{name}.svg").write_text(svg, encoding="utf-8", newline="\n")
        (folder / f"{name}.dxf").write_text(dxf, encoding="ascii", newline="\n")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*", help="optional A-Z names for the heart insert")
    parser.add_argument("--dictionary", type=Path, help="word list required when names are provided")
    parser.add_argument("--font", type=Path, default=scrabble_names.DEFAULT_FONT_PATH)
    parser.add_argument("--paw-after", help="optional decorative paw after this name")
    parser.add_argument("--output", type=Path, default=Path("outputs") / "valentines-names")
    args = parser.parse_args(argv)
    try:
        _, _, opening = heart_geometry()
        if args.names:
            if args.dictionary is None:
                raise ValueError("--dictionary is required when names are provided")
            names = scrabble_names.normalize_words(args.names, "Names")
            board = scrabble_names.layout_names(
                names, scrabble_names.load_dictionary(args.dictionary), args.paw_after,
                fits_opening=lambda cells: fits_polygon(cells, opening),
            )
            glyphs = scrabble_names.load_font_glyphs(args.font)
            svg = scrabble_names.render_svg(board, glyphs)
            dxf = scrabble_names.render_dxf(board, glyphs)
        elif args.paw_after:
            raise ValueError("--paw-after requires names")
    except ValueError as exc:
        parser.error(str(exc))

    write_templates(HOLIDAY_FOLDER)
    print(f"Wrote heart backer and frame templates to {HOLIDAY_FOLDER}")
    if args.names:
        args.output.with_suffix(".svg").write_text(svg, encoding="utf-8", newline="\n")
        args.output.with_suffix(".dxf").write_text(dxf, encoding="ascii", newline="\n")
        print(f"Wrote {args.output.with_suffix('.svg')} and {args.output.with_suffix('.dxf')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
