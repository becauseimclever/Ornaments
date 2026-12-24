# Valentine's Day Scripts

Run these commands from the **repository root**:

```powershell
python -m pip install -r ValentinesDay\scripts\requirements.txt
python -m ValentinesDay.scripts.valentines_ornament
```

With no names, the generator writes the heart backer and frame DXF/SVG templates into `ValentinesDay`.

To generate name artwork:

```powershell
python -m ValentinesDay.scripts.valentines_ornament ALICE ELI --dictionary outputs\nwl2023-two-letter-words.txt --output outputs\valentines-names
```

Use your own word list for broader dictionary support; the temporary two-letter subset is not a complete lexicon. The local Scrabbles font ZIP at the repository root is the default font input; override it with `--font <path>`. Use `--paw-after <name>` for an attached decorative paw tile.

This module reuses the [shared Scrabbles generator](../../scripts/scrabble_names.py), including name-word validation, font outlines, 8.1 mm tile pitch, 1 mm box gaps, and 0.5 mm cut margins. Its fit check uses the actual heart opening instead of a circle. Generated inserts have `CUT` and `ENGRAVE` layers and identical SVG/DXF glyph outlines.

The command also refreshes the base templates. Name outputs belong in the Git-ignored `outputs` folder. No font or dictionary is needed to regenerate just the templates.

Run the focused tests from the repository root:

```powershell
python -m unittest discover -s ValentinesDay\scripts -p "test_*.py"
```
