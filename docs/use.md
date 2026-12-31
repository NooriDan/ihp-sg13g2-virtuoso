# Use the SG13G2 library in Virtuoso

How to draw, check, extract and simulate with the library. To build or add it, see
[Install](https://github.com/NooriDan/ihp-sg13g2-virtuoso/blob/main/docs/install.md).

## Draw

- **Substrate:** devices without a substrate pin use the global net `sub!`. The menu item *Add substrate tie* connects
  it to `gnd!` in the test bench; without a tie it floats. If the substrate net of your chip has another name, set the
  property `bn` of `rppd`, `rhigh`, `rsil` and `sg13_svaricap` to that name, for example `vss`. Layout versus schematic
  (LVS) fails otherwise.
- **Transistors with `ng` > 1:** the gate, source and drain fingers are separate. You connect them, as in KLayout.
- **Parameters:** the dialogs put lengths on the 5 nm grid. Unlike the KLayout dialogs, they do not calculate
  resistance, capacitance or size from each other.
- **Stream out:** *File > Export > Stream* finds the layer map by itself. On the command line, use
  `strmout ... -layerMap /path/to/SG13G2/SG13G2.layermap -convertPin geometry`.

## Check a layout

Open the layout and run the design rule check (DRC) or LVS from one of two menus:

| | Calibre menu | IHP SG13G2 menu |
|---|---|---|
| runs | Calibre | KLayout or Calibre |
| DRC | *Run nmDRC*; other decks with *File > Load Runset* | *DRC...* |
| LVS | *Run nmLVS* | *LVS...* |
| results | Calibre's own viewer | DRC: a list in Virtuoso that zooms to each mark; LVS: a message and the report |

- **The IHP SG13G2 menu** also exports GDS and CDL, sets up corners in the simulation environment, and opens IHP's
  documents.
- **Calibre LVS** converts the exported schematic by itself.

- **Other DRC decks:** the runsets are `calibre/drc_antenna.runset`, `drc_density.runset` and `drc_maximal.runset` in
  the library.
- **Programs that are not on the path:** set `SG13G2_KLAYOUT`, `SG13G2_CALIBRE`, `SG13G2_PYTHON` or `SG13G2_PDFVIEWER`.
- **Inductors and metal-oxide-metal capacitors** (`cap_cmomi`, `cap_cmomf`): Calibre LVS compares only their
  connections. It does not find a wrong width, spacing, diameter or number of turns. Run KLayout LVS too when a layout
  holds one.
- ***Run PEX* and *Run xACT*** have no rules in this library. Use Quantus, as below.

## Extract parasitics

Extraction runs from the source tree; the installed library and its menu do not have it. It uses Quantus on the LVS
result of Calibre, for the corners typ, min and max. `make ota` shows the whole way on an amplifier, from the drawing to
the simulation after layout. For your own cell, call `lvs()` and `extract()` of `calibre/pex.py` as `example/ota.py`
does. They take their settings from the environment that `make` sets up, so run your script from a `make` target. The
first run of a corner characterises the layer stack, which takes one to two hours.

| type | extracts |
|---|---|
| `r` | resistance |
| `c`, `cg` | capacitance: coupled, or all to ground |
| `rc` | both |
| `c_fs`, `rc_fs` | the same with the field solver |

The fast tables (`c`, `cg`, `rc`) leave out most of the capacitance between a gate and its source and drain. The field
solver has it. IHP's transistor model has a switch for this, `pre_layout`, and the two must fit together. These
frequencies of a ring oscillator with 101 transistors, at the typical corner in Spectre, show the effect. The circuit is
not in this repository. Digital cells need `rc_fs` too.

| extraction | `pre_layout` | frequency | |
|---|---|---|---|
| `rc_fs` | 0 | 800 MHz | use this |
| `rc` | 1, the model's default | 753 MHz | a quick first look, 6 % low |
| `rc` | 0 | 965 MHz | wrong: the capacitance at the gate edges is missing |
| `rc_fs` | 1 | 649 MHz | wrong: that capacitance is counted twice |

- **Resistors:** set `postsim=1` on `rppd`, `rhigh` and `rsil` in a netlist after layout. IHP's models then leave out
  what the extraction supplies.
- **Speed:** the field solver runs on several processors when you add `\ndistributed_processing -multi_cpu 16` to its
  line in `[pex] solver` of `config/calibre.toml` in the source tree. With 16 processors, a cell of 156 transistors
  takes about 40 seconds and one of 5131 about 12 minutes. Ask for one type at a time then; several at once can stall.

## Simulate

- **Model file:** the Analog Design Environment (ADE) takes `models/sg13g2.scs`, section `tt`, by itself. The sections
  `tt`, `ss`, `ff`, `sf` and `fs` set all device families together. For another mix, such as fast MOS with slow
  resistors, include the `corner*.scs` files with their own sections.
- **Monte Carlo:** use section `tt`. It holds the process and mismatch statistics. Without a Monte Carlo analysis it is
  the typical case.
- **Inductors:** the kit has no model for them. The netlist calls the subcircuits `sg13g2_inductor` and
  `sg13g2_inductor3`. Supply them from your own electromagnetic simulation; without them Spectre stops and names the
  missing one.
- **Operating points:** a transistor is a subcircuit, so its values are at names such as `M0.nsg13_lv_nmos:gm`.
- **Example:** `make example` in the source tree builds a five-stage ring oscillator and runs a transient, periodic
  steady state, phase noise, 45 corners of process, voltage and temperature, and Monte Carlo with yield.

## Next steps

[Verification](https://github.com/NooriDan/ihp-sg13g2-virtuoso/blob/main/docs/verification.md) lists the results of the
comparison with IHP's kit, the known differences and the limits.
