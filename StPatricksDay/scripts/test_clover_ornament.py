import math
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from shapely.geometry import Point, Polygon

from scripts import scrabble_names
from StPatricksDay.scripts.clover_ornament import clover_geometry, write_templates
from ValentinesDay.scripts.valentines_ornament import fits_polygon, render_template


class CloverOrnamentTests(unittest.TestCase):
    def test_four_heart_shaped_leaves_join_a_roomy_center(self):
        backer, _, opening = clover_geometry()
        outline = Polygon(backer.exterior)
        samples = [
            outline.covers(Point(48 * math.cos(index * math.tau / 720), 48 * math.sin(index * math.tau / 720)))
            for index in range(720)
        ]
        self.assertEqual(sum(inside and not samples[index - 1] for index, inside in enumerate(samples)), 4)
        for x, y in ((58, 0), (0, 58), (-58, 0), (0, -58)):
            self.assertFalse(outline.covers(Point(x, y)))
        self.assertTrue(outline.covers(Point(58, 14)))
        self.assertTrue(opening.covers(Point(0, 0).buffer(34.9, quad_segs=128)))
        self.assertTrue(fits_polygon(
            [(column, row) for column in range(-3, 4) for row in range(-2, 3)], opening
        ))

    def test_dimensions_hole_and_connected_frame(self):
        backer, frame, opening = clover_geometry()
        for shape in (backer, frame, opening):
            self.assertIsInstance(shape, Polygon)
            self.assertTrue(shape.is_valid)
        self.assertEqual(backer.bounds, (-60.0, -60.0, 60.0, 60.0))
        self.assertEqual(frame.bounds, backer.bounds)
        self.assertEqual(len(backer.interiors), 1)
        self.assertEqual(len(frame.interiors), 2)
        hole = backer.interiors[0]
        self.assertAlmostEqual(hole.bounds[2] - hole.bounds[0], 5.0)
        self.assertAlmostEqual(hole.bounds[3] - hole.bounds[1], 5.0)
        self.assertAlmostEqual(frame.union(opening).area, backer.area, places=4)
        self.assertFalse(fits_polygon([(0, -5)], opening))
        self.assertFalse(fits_polygon([(5, -5)], opening))

    def test_shared_name_layout_fits_the_clover(self):
        _, _, opening = clover_geometry()
        board = scrabble_names.layout_names(
            ["ALICE", "ELI"], set(), fits_opening=lambda cells: fits_polygon(cells, opening)
        )
        self.assertTrue(fits_polygon(board, opening))
        for word in ("ALICE", "ELI"):
            self.assertTrue(any(
                scrabble_names._word_at(board, cell, direction) == word
                for cell in board for direction in ((1, 0), (0, 1))
            ))

    def test_exports_have_closed_cut_contours_and_four_template_files(self):
        backer, frame, _ = clover_geometry()
        for shape in (backer, frame):
            svg, dxf = render_template(shape)
            path = ET.fromstring(svg).find("{http://www.w3.org/2000/svg}path")
            self.assertEqual(path.attrib["d"].count("Z"), 1 + len(shape.interiors))
            self.assertEqual(dxf.count("\nPOLYLINE\n"), 1 + len(shape.interiors))
        with tempfile.TemporaryDirectory() as temp:
            write_templates(Path(temp))
            self.assertEqual(len(list(Path(temp).glob("*"))), 4)


if __name__ == "__main__":
    unittest.main()
