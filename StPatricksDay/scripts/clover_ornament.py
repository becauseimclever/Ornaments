"""Generate four-leaf clover templates and Scrabbles names for St. Patrick's Day."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from shapely.geometry import Point, Polygon
from shapely.affinity import rotate
from shapely.ops import unary_union

from scripts import scrabble_names
from ValentinesDay.scripts.valentines_ornament import fits_polygon, render_template

HOLIDAY_FOLDER = Path(__file__).resolve().parents[1]
CLOVER_SIZE_MM = 120.0
FRAME_WIDTH_MM = 5.0
HANGING_HOLE_DIAMETER_MM = 5.0


def clover_geometry() -> tuple[Polygon, Polygon, Polygon]:
    curves = (
        [(0.0, 0.0), (14.0, 16.0), (24.0, 30.0), (38.0, 30.0)],
        [(38.0, 30.0), (52.0, 34.0), (60.0, 26.0), (60.0, 14.0)],
        [(60.0, 14.0), (60.0, 7.0), (56.0, 3.0), (52.0, 0.0)],
        [(52.0, 0.0), (56.0, -3.0), (60.0, -7.0), (60.0, -14.0)],
        [(60.0, -14.0), (60.0, -26.0), (52.0, -34.0), (38.0, -30.0)],
        [(38.0, -30.0), (24.0, -30.0), (14.0, -16.0), (0.0, 0.0)],
    )
    points = [curves[0][0]]
    for curve in curves:
        points.extend(scrabble_names._flatten_curve(curve, 0.001))
    leaf = Polygon(points)
    outline = unary_union([
        Point(0, 0).buffer(40.0, quad_segs=128),
        *(rotate(leaf, angle, origin=(0, 0)) for angle in range(0, 360, 90)),
    ])
    if not isinstance(outline, Polygon) or not outline.is_valid:
        raise ValueError("Clover leaves must form a valid connected outline")
    hole_center = Point(0, CLOVER_SIZE_MM / 2 - 16.0)
    hanger = hole_center.buffer(5.0, quad_segs=64)
    hole = hole_center.buffer(HANGING_HOLE_DIAMETER_MM / 2, quad_segs=64)
    opening = outline.buffer(-FRAME_WIDTH_MM, quad_segs=64).difference(hanger)
    backer = outline.difference(hole)
    frame = backer.difference(opening)
    if not all(isinstance(shape, Polygon) and shape.is_valid for shape in (backer, frame, opening)):
        raise ValueError("Clover geometry must consist of valid connected polygons")
    if not outline.contains(hanger):
        raise ValueError("Hanging support must fit inside the clover")
    return backer, frame, opening


def write_templates(folder: Path) -> None:
    backer, frame, _ = clover_geometry()
    for name, shape in (("clover-backer-cut-x1", backer), ("clover-frame-cut-x1", frame)):
        svg, dxf = render_template(shape)
        (folder / f"{name}.svg").write_text(svg, encoding="utf-8", newline="\n")
        (folder / f"{name}.dxf").write_text(dxf, encoding="ascii", newline="\n")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*", help="optional A-Z names for the clover insert")
    parser.add_argument("--dictionary", type=Path, help="word list required when names are provided")
    parser.add_argument("--font", type=Path, default=scrabble_names.DEFAULT_FONT_PATH)
    parser.add_argument("--paw-after", help="optional decorative paw after this name")
    parser.add_argument("--output", type=Path, default=Path("outputs") / "st-patricks-names")
    args = parser.parse_args(argv)
    try:
        _, _, opening = clover_geometry()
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
    print(f"Wrote clover backer and frame templates to {HOLIDAY_FOLDER}")
    if args.names:
        args.output.with_suffix(".svg").write_text(svg, encoding="utf-8", newline="\n")
        args.output.with_suffix(".dxf").write_text(dxf, encoding="ascii", newline="\n")
        print(f"Wrote {args.output.with_suffix('.svg')} and {args.output.with_suffix('.dxf')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
