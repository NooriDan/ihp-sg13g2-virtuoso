# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/).

## Unreleased

## [0.1.0] - 2027-01-01

First release, tested with the two sets of tools in [Install](docs/install.md#tool-versions).

### Added

- Library `SG13G2`: technology file, 42 parameterised cells, 8 vias, and 43 symbols with netlists for Spectre and LVS.
- Spectre models with corners and Monte Carlo statistics, compared with ngspice.
- DRC and LVS rules for Calibre, converted from IHP's KLayout decks, and extraction with Quantus.
- A menu in Virtuoso for DRC and LVS with KLayout or Calibre, GDS and CDL export, and simulation corners.
- Two examples: a ring oscillator, and a five-transistor amplifier with its test benches in ADE Assembler, taken from
  the drawing to the simulation after layout (`make ota`).
- MIT License, with the exceptions in [NOTICE](NOTICE).

### Fixed before the release

These concern copies built from the source tree before v0.1.0.

- Calibre DRC: rules for cuts of exact size (`V1.a` to `V4.a`, `TV1.a`, `TV2.a`, `Sdiod.d`, `Sdiod.e`) accepted a cut
  with only one side right, for example two merged vias. Both sides are checked now, as in IHP's deck.
- The library loads its `display.drf` itself when the project has none, instead of showing "undefined packets".
- Symbols: the name and the parameters of a device no longer lie on a wire that leaves to the right.

[0.1.0]: https://github.com/NooriDan/ihp-sg13g2-virtuoso/releases/tag/v0.1.0
