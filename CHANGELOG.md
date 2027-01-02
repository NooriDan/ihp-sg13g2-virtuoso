# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/).

## [0.1.2] - 2027-01-01

### Fixed

- Extraction stopped without a netlist for every layout that has cells in it. The list of Calibre commands that came with
  0.1.1 lacked five that such layouts need. Layouts without cells in them were not affected, nor were DRC, LVS and
  the library itself.

## [0.1.1] - 2027-01-01

### Added

- Optional libraries `sg13g2_stdcell`, `sg13g2_io` and `sg13g2_sram`: IHP's 84 standard cells, 22 I/O cells and
  30 SRAMs with symbol, schematic, layout, abstract and Verilog views (`make cells`, [Cells](docs/cells.md)).
- *Add fill...* in the menu: fill shapes with IHP's macros, in a cell of their own, and the density of each layer before
  and after ([Fill](docs/fill.md)).
- Recordings of a PLL designed with the library, of the installation, and from DRC to the simulation after layout.

### Changed

- The LVS dialog takes the layout view of the window it is opened from.
- Extraction asks Calibre only for what it needs, in a list of its own (`[pex.query]` in `config/calibre.toml`), written to
  the folder `quantus_in` of an LVS run.

### Fixed

- The menu shows its messages: after DRC, LVS and every other command the window with the result did not appear, only an
  error in the main window of Virtuoso. `make menu` now looks for these windows.
- The option for density rules in the DRC dialog had no effect with KLayout, because IHP keeps them in a deck of their own;
  now that deck runs too.
- `SPECTRE_JOBS = 1` runs one Virtuoso or Spectre session at a time in every build and test target.
- The installation page has the first step, run times and how to start Virtuoso in a container.

## [0.1.0] - 2027-01-01

First release, tested with the two sets of tools in [Install](docs/install.md#tool-versions).

### Added

- Library `SG13G2`: technology file, 42 parameterised cells, 8 vias, and 43 symbols with netlists for Spectre and LVS.
- Spectre models with corners and Monte Carlo statistics, compared with ngspice.
- DRC and LVS rules for Calibre, converted from IHP's KLayout decks, and extraction with Quantus.
- A menu in Virtuoso for DRC and LVS with KLayout or Calibre, GDS and CDL export, and simulation corners.
- Two examples: a ring oscillator, and a 5T OTA with its test benches in ADE Assembler, taken from
  the drawing to the simulation after layout (`make ota`).
- MIT License, with the exceptions in [NOTICE](NOTICE).

### Fixed before the release

These concern copies built from the source tree before v0.1.0.

- Calibre DRC: rules for cuts of exact size (`V1.a` to `V4.a`, `TV1.a`, `TV2.a`, `Sdiod.d`, `Sdiod.e`) accepted a cut
  with only one side right, for example two merged vias. Both sides are checked now, as in IHP's deck.
- The library loads its `display.drf` itself when the project has none, instead of showing "undefined packets".
- Symbols: the name and the parameters of a device no longer lie on a wire that leaves to the right.

[0.1.2]: https://github.com/NooriDan/ihp-sg13g2-virtuoso/releases/tag/v0.1.2
[0.1.1]: https://github.com/NooriDan/ihp-sg13g2-virtuoso/releases/tag/v0.1.1
[0.1.0]: https://github.com/NooriDan/ihp-sg13g2-virtuoso/releases/tag/v0.1.0
