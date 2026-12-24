# St. Patrick's Day Scripts

Run from the **repository root**:

```powershell
python -m pip install -r StPatricksDay\scripts\requirements.txt
python -m StPatricksDay.scripts.clover_ornament
```

With no names, the generator writes four-leaf clover backer/frame DXF and SVG templates into `StPatricksDay`. Broad, heart-shaped leaves meet a large shared center rather than joining only at their tips.

To generate a name insert:

```powershell
python -m StPatricksDay.scripts.clover_ornament ALICE ELI --dictionary outputs\nwl2023-two-letter-words.txt --output outputs\st-patricks-names
```

Use your own word list for broader support; the temporary two-letter subset is not a complete lexicon. The local Scrabbles ZIP is the default font input; override with `--font <path>`. Use `--paw-after <name>` for an attached decorative paw tile.

Names reuse the [shared Scrabbles generator](../../scripts/scrabble_names.py): connected name words, validated crossings, 8.1 mm tile pitch, 1 mm box gaps, 0.5 mm cut margins, and matching SVG/DXF glyph outlines. The fit check uses the clover opening, including its leaf valleys and hanging support. Inserts use `CUT` and `ENGRAVE` layers; configure closed font contours for filled engraving.

The command also refreshes the base templates. Generated name outputs remain in the Git-ignored `outputs` folder.

```powershell
python -m unittest discover -s StPatricksDay\scripts -p "test_*.py"
```
