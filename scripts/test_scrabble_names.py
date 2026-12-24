import math
import tempfile
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

from scripts.scrabble_names import (
    INNER_RADIUS_MM,
    TILE_SIZE_MM,
    PAW_SYMBOL,
    _boards_with_paw,
    _cut_edges,
    _has_corner_contacts,
    _try_place,
    _word_at,
    layout_names,
    load_font_glyphs,
    main,
    render_dxf,
    render_svg,
)


class ScrabbleNamesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.font_path = Path(cls.temp.name) / "tiles.ttf"
        letters = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
        builder = FontBuilder(1000, isTTF=True)
        builder.setupGlyphOrder([".notdef", *letters])
        builder.setupCharacterMap({ord(letter): letter for letter in letters})
        outlines = {}
        for letter in [".notdef", *letters]:
            pen = TTGlyphPen(None)
            for vertices in (
                [(0, 0), (400, 0), (400, 400), (0, 400)],
                [(20, 20), (380, 20), (380, 380), (20, 380)],
                [(100, 100), (200, 300), (300, 100)],
                [(0, 0), (400, 0), (400, 400), (0, 400)],
            ):
                pen.moveTo(vertices[0])
                if len(vertices) == 3:
                    pen.qCurveTo((200, 400), vertices[-1])
                else:
                    for point in vertices[1:]:
                        pen.lineTo(point)
                pen.closePath()
            outlines[letter] = pen.glyph()
        builder.setupGlyf(outlines)
        builder.setupHorizontalMetrics({letter: (464, 0) for letter in outlines})
        builder.setupHorizontalHeader(ascent=800, descent=-200)
        builder.setupNameTable({"familyName": "Test Tiles", "styleName": "Regular"})
        builder.setupOS2()
        builder.setupPost()
        builder.save(cls.font_path)
        cls.glyphs = load_font_glyphs(cls.font_path)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_layout_connects_names_and_fits_cutline(self):
        board = layout_names(["CAT", "CAR"], set())
        self.assertEqual(len(board), 5)
        half = TILE_SIZE_MM / 2
        for column, row in board:
            for dx in (-half, half):
                for dy in (-half, half):
                    self.assertLessEqual(
                        math.hypot(column * TILE_SIZE_MM + dx, -row * TILE_SIZE_MM + dy),
                        INNER_RADIUS_MM + 1e-9,
                    )
        for word in ("CAT", "CAR"):
            self.assertTrue(any(
                _word_at(board, cell, direction) == word
                for cell in board for direction in ((1, 0), (0, 1))
            ))

    def test_cross_words_must_be_valid(self):
        board = {(-1, 0): "C", (0, 0): "A", (1, 0): "T"}
        self.assertIsNone(
            _try_place("DOG", board, (-1, -1), (1, 0), set(), {"CAT", "DOG"})
        )
        self.assertIsNotNone(_try_place(
            "DOG", board, (-1, -1), (1, 0), {"DC", "OA", "GT"}, {"CAT", "DOG"}
        ))

    def test_too_long_name_fails_without_partial_layout(self):
        with self.assertRaisesRegex(ValueError, "does not fit"):
            layout_names(["ABCDEFGHIJKLMNOP"], set())

    def test_paw_attaches_after_name_in_either_orientation_without_collisions(self):
        for direction in ((1, 0), (0, 1)):
            dx, dy = direction
            board = {(index * dx, index * dy): letter for index, letter in enumerate("CAT")}
            candidates = list(_boards_with_paw(board, "CAT"))
            self.assertEqual(len(candidates), 1)
            self.assertEqual(candidates[0][(3 * dx, 3 * dy)], PAW_SYMBOL)
            blocked = {**board, (3 * dx + dy, 3 * dy + dx): "X"}
            self.assertFalse(list(_boards_with_paw(blocked, "CAT")))

        decorated = layout_names(["CAT", "CAR"], set(), paw_after="cat")
        self.assertEqual(list(decorated.values()).count(PAW_SYMBOL), 1)
        root = ET.fromstring(render_svg(decorated, self.glyphs))
        paths = root.findall(".//{http://www.w3.org/2000/svg}path")
        self.assertEqual(len(paths), len(decorated))
        self.assertTrue(any(path.attrib["d"].count("Z") == 7 for path in paths))
        with self.assertRaisesRegex(ValueError, "match a supplied name"):
            layout_names(["CAT"], set(), paw_after="DOG")

    def test_diagonal_tile_contacts_are_unsafe_until_joined_by_an_edge(self):
        board = {(0, 0): "A", (1, 1): "B"}
        self.assertTrue(_has_corner_contacts(board))
        board[(1, 0)] = "C"
        self.assertFalse(_has_corner_contacts(board))
        self.assertTrue(_has_corner_contacts({(0, 0): "A", (-1, 1): "B"}))

    def test_font_borders_have_one_mm_gap_and_duplicate_contours_are_removed(self):
        self.assertEqual(len(self.glyphs["A"]), 3)
        self.assertTrue(any(len(contour) > 4 for contour in self.glyphs["A"]))
        xs = [x for contour in self.glyphs["A"] for x, _ in contour]
        ys = [y for contour in self.glyphs["A"] for _, y in contour]
        self.assertAlmostEqual(TILE_SIZE_MM + min(xs) - max(xs), 1.0)
        self.assertAlmostEqual(TILE_SIZE_MM + min(ys) - max(ys), 1.0)
        edges = _cut_edges({(0, 0): "A"})
        degrees = Counter(point for edge in edges for point in edge)
        self.assertTrue(all(degree == 2 for degree in degrees.values()))
        cut_right = max(x for edge in edges for x, _ in edge)
        self.assertAlmostEqual(cut_right - max(xs), 0.5)
        next_box_left = TILE_SIZE_MM + min(xs)
        self.assertAlmostEqual(next_box_left - cut_right, 0.5)
        self.assertAlmostEqual(next_box_left - max(xs), 1.0)

    def test_svg_and_dxf_use_identical_closed_glyph_outlines(self):
        board = {(0, 0): "Q", (1, -1): "W"}
        root = ET.fromstring(render_svg(board, self.glyphs))
        paths = root.findall(
            ".//{http://www.w3.org/2000/svg}g[@id='ENGRAVE']/{http://www.w3.org/2000/svg}path"
        )
        self.assertEqual(len(paths), 2)
        self.assertFalse(root.findall(".//{http://www.w3.org/2000/svg}text"))
        lines = render_dxf(board, self.glyphs).splitlines()
        tags = list(zip(lines[::2], lines[1::2]))
        contours = []
        current = None
        vertex = None
        for code, value in tags:
            if code == "0":
                if vertex is not None:
                    current.append((float(vertex["10"]), float(vertex["20"])))
                    vertex = None
                if value == "POLYLINE":
                    current = []
                elif value == "VERTEX":
                    vertex = {}
                elif value == "SEQEND":
                    contours.append(current)
                    current = None
            elif vertex is not None:
                vertex[code] = value
        self.assertEqual(len(contours), 6)
        svg_points = []
        for path in paths:
            svg_points.extend(
                tuple(map(float, item.split(",")))
                for item in path.attrib["d"].split()
                if "," in item
            )
            self.assertEqual(path.attrib["d"].count("Z"), 3)
        dxf_points = [(60 + x, 60 - y) for contour in contours for x, y in contour]
        self.assertEqual(len(svg_points), len(dxf_points))
        for svg_point, dxf_point in zip(svg_points, dxf_points):
            for a, b in zip(svg_point, dxf_point):
                self.assertAlmostEqual(a, b, places=4)
        self.assertNotIn("\nTEXT\n", "\n".join(lines))

    def test_zip_font_and_cli_generate_both_formats(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive_path = root / "font.zip"
            with ZipFile(archive_path, "w") as archive:
                archive.write(self.font_path, "tiles.ttf")
            self.assertEqual(load_font_glyphs(archive_path), self.glyphs)
            dictionary = root / "words.txt"
            dictionary.write_text("A\nI\nCAT\nCAR\n", encoding="utf-8")
            output = root / "ornament"
            self.assertEqual(main([
                "--font", str(archive_path), "--dictionary", str(dictionary),
                "--output", str(output), "CAT", "CAR",
            ]), 0)
            self.assertTrue(output.with_suffix(".svg").is_file())
            self.assertTrue(output.with_suffix(".dxf").is_file())
            with self.assertRaisesRegex(ValueError, "Cannot read font"):
                load_font_glyphs(root / "missing.ttf")


if __name__ == "__main__":
    unittest.main()
