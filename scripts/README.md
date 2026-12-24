# Shared Ornament Scripts

## Scrabble-style name ornament

[`scrabble_names.py`](./scrabble_names.py) arranges supplied name words as connected Scrabble-style tiles and writes matching SVG and DXF files. The names are accepted as custom words; every other word created by a crossing must be present in the supplied dictionary. The script does not bundle a Scrabble lexicon.

The artwork uses an 8.1 mm tile pitch. By default, every tile stays inside the 110 mm circular opening of the existing 120 mm Christmas ornament frame. The [Valentine's Day](../ValentinesDay/scripts/README.md) and [St. Patrick's Day](../StPatricksDay/scripts/README.md) generators reuse this module with their own opening-fit checks. The Scrabbles font supplies the tile borders, characters, and scores; these replace all manually drawn squares and text. The font's tile bounds are normalized to 7.1 x 7.1 mm, leaving a 1 mm gap in both directions. Grid positions are fixed for crossword alignment; the supplied font has no kerning table.

Both formats contain the same flattened glyph outlines (curve tolerance: 0.005 mm), so no installed font is needed to view or import the artwork. Duplicate contours are removed. `CUT` follows the tile-cell perimeter, leaving 0.5 mm between the cut edge and the engraved box edge. Separate pieces placed edge-to-edge therefore retain a 1 mm box-to-box gap. This is nominal geometry without laser kerf compensation. `ENGRAVE` contains closed outlines for **filled engraving**, including the font's border and score; configure the laser software for fill engraving, not cutting these contours. SVG uses compound paths with even-odd fill and red cut lines.

Run all commands from the **repository root**. Install the dependency and provide the font locally:

```powershell
python -m pip install -r scripts\requirements.txt
```

The default font input is `scrabbles.zip` at the repository root. Alternatively, use `--font <path>` with a TTF, OTF, or ZIP containing exactly one font. Obtain [Scrabbles from dafont](https://www.dafont.com/scrabbles.font) and check its terms for your intended use. The supplied archive has no license text and is ignored by Git; it is not redistributed here.

The layout enforces connected placements and validates every formed crossing word. Final layouts with corner-only tile contacts are rejected to avoid ambiguous cut junctions. Names are allowed as custom words. This is an ornament layout, not a full game board: it does not model premium squares, racks, turn limits, or game scoring.

Provide a plain UTF-8 word list with one A-Z word per line:

```powershell
python -m scripts.scrabble_names --dictionary words.txt --names-file names.txt --output ornament
```

`names.txt` also contains one A-Z name word per line. Alternatively, pass names as positional arguments:

```powershell
python -m scripts.scrabble_names --dictionary words.txt ALICE ELI
```

The script writes an SVG and DXF using the selected output prefix.

Use `--paw-after <name>` to append an attached dog paw tile immediately after that name's final letter, horizontally or vertically as laid out. The solver reserves the decorative tile, checks its frame clearance, and avoids contacts with other names. The paw is an original procedural icon (a central pad and four toes) inside the font's matching border; it is not a Scrabble letter and is exempt from dictionary checks.

```powershell
python -m scripts.scrabble_names --dictionary words.txt --names-file names.txt --paw-after SVEN --output ornament
```

Run the tests with:

```powershell
python -m unittest discover -s scripts -p "test_*.py"
```
