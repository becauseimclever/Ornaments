# Ornaments

A collection of scripts, DXF files, and other resources for designing and making ornaments. The project is holiday-agnostic, with Christmas projects first.

## Holidays

- [Christmas](./Christmas/README.md): circular backer and frame templates.
- [Valentine's Day](./ValentinesDay/README.md): heart-shaped backer and frame templates with matching Scrabbles name inserts.
- [St. Patrick's Day](./StPatricksDay/README.md): tightly grouped four-leaf clover backer and frame templates with a roomy center for Scrabbles names.

## Shared scripts

The [root-level scripts folder](./scripts/README.md) contains the Scrabble-style name generator, its dependencies, and tests. Holiday-specific generators reuse it with their own opening shapes.

## External sources

The Scrabble-style name generator uses the **Scrabbles** font, obtained from [dafont.com](https://www.dafont.com/scrabbles.font), for tile borders, letters, and point values. The font archive is not redistributed in this repository. Check the source's usage terms before using the font.

- [FontTools](https://github.com/fonttools/fonttools) reads the font and converts glyphs into vector outlines.
- [Shapely](https://shapely.readthedocs.io/) offsets the heart and clover frames and checks that name tiles fit inside their openings.
- The temporary North American two-letter word list used for local examples comes from [Odds The Law's NWL2023 list](https://www.oddsthelaw.com/scrabble/two-letter-words). This is a 107-word subset, not a complete Scrabble dictionary; the file is kept in the ignored `outputs` folder.
