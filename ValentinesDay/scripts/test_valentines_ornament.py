import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from shapely.geometry import box

from scripts import scrabble_names
from ValentinesDay.scripts.valentines_ornament import (
    fits_polygon,
    heart_geometry,
    render_template,
    write_templates,
)


class HeartOrnamentTests(unittest.TestCase):
    def test_backer_and_frame_have_matching_120_mm_bounds_and_hanging_holes(self):
        backer, frame, opening = heart_geometry()
        self.assertEqual(backer.bounds, (-60.0, -60.0, 60.0, 60.0))
        self.assertEqual(frame.bounds, backer.bounds)
        self.assertEqual(len(backer.interiors), 1)
        hole = backer.interiors[0]
        self.assertAlmostEqual(hole.bounds[2] - hole.bounds[0], 5.0)
        self.assertAlmostEqual(hole.bounds[3] - hole.bounds[1], 5.0)
        self.assertTrue(frame.is_valid)
        self.assertTrue(opening.is_valid)
        self.assertAlmostEqual(frame.union(opening).area, backer.area, places=4)

    def test_heart_fit_excludes_upper_cleft_and_hanging_support(self):
        _, _, opening = heart_geometry()
        self.assertTrue(scrabble_names._fits_opening([(0, -4)]))
        self.assertFalse(fits_polygon([(0, -4)], opening))
        self.assertTrue(fits_polygon([(0, 0)], opening))

    def test_names_use_shared_rules_and_all_tile_boxes_fit_heart(self):
        _, _, opening = heart_geometry()
        board = scrabble_names.layout_names(
            ["ALICE", "ELI"], set(), fits_opening=lambda cells: fits_polygon(cells, opening)
        )
        for column, row in board:
            self.assertTrue(opening.covers(box(
                column * 8.1 - 4.05, -row * 8.1 - 4.05,
                column * 8.1 + 4.05, -row * 8.1 + 4.05,
            )))
        for word in ("ALICE", "ELI"):
            self.assertTrue(any(
                scrabble_names._word_at(board, cell, direction) == word
                for cell in board for direction in ((1, 0), (0, 1))
            ))

    def test_template_exports_include_closed_outer_and_inner_cut_contours(self):
        backer, frame, _ = heart_geometry()
        for shape in (backer, frame):
            svg, dxf = render_template(shape)
            root = ET.fromstring(svg)
            path = root.find("{http://www.w3.org/2000/svg}path")
            self.assertEqual(path.attrib["d"].count("Z"), 1 + len(shape.interiors))
            self.assertEqual(dxf.count("\nPOLYLINE\n"), 1 + len(shape.interiors))
            self.assertNotIn("\nTEXT\n", dxf)
            self.assertIn("\n8\nCUT\n", dxf)
        with tempfile.TemporaryDirectory() as temp:
            write_templates(Path(temp))
            self.assertEqual(len(list(Path(temp).glob("*"))), 4)


if __name__ == "__main__":
    unittest.main()
