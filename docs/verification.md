# Verification

This page lists what was compared with IHP's kit, the results, and what the library does not cover. The reference is
always the IHP Open PDK at the commit in `config/kit.toml`. **Nothing here was compared with measured silicon.**

## Layout, netlist, design rules and extraction

| check | result |
|---|---|
| layout of 229 variants of the parameterised cells, layer by layer | 228 identical; one differs by less than 2 nm |
| LVS of 194 cells with KLayout | 150 match; the other 44 fail with IHP's own layouts too |
| Calibre LVS of the same cells | same verdict for 188 |
| Calibre LVS of 25 wrong schematics | 25 found |
| Calibre DRC, four decks, 120 layouts | same places marked, or a reason in `config/calibre.toml` |
| extracted resistance and capacitance per area, corners typ, min, max | within 0.1 % of IHP's layer stack |
| extraction (`rc`) of seven PLL layouts, four of them with cells in them, up to 5185 transistors, with Quantus 21.20 and 23.11 | all complete; same netlists as with the command list of v0.1.0 |
| wires of an amplifier, Quantus against Magic | total capacitance 2.6 % lower with Quantus; Magic uses simpler formulas |

- **The six LVS verdicts that differ:** four resistors with bends, which KLayout measures differently, and two
  inductors. Calibre compares only the connections of inductors and of the capacitors `cap_cmomi` and `cap_cmomf`.
- **Errors that IHP's KLayout decks miss:** spaces between two wide lines (`M1.f` to `M5.f`, `TM2.bR`), density windows
  on chips of 800 to 1200 µm, and `CntB.g1`. The Calibre rules report them.
- **Rules without a test layout from IHP:** 328 of the main deck and 38 of the maximal deck. For these,
  `config/drc_patterns.txt` and `calibre/patterns.rb` draw one, so that every rule is triggered.
- **Cuts of exact size:** IHP's layouts hold no cut with one side right and the other wrong. `config/drc_sizes.txt`
  draws them for the contact, via and Schottky-bar rules, with a legal cut for each.
- **Extraction** follows the layer stack that IHP publishes. It is not calibrated against measured structures.

## Example amplifier

![Recording: DRC, LVS, extraction and simulation of the example amplifier](images/verify.webp)

The recording is put together from real runs, without the waits and with a drawn pointer.

`make ota` draws a 5T OTA of 11.0 x 16.7 µm, checks it with Calibre and KLayout, extracts it and simulates it. Typical
corner, 27 °C, 100 fF load:

| quantity | schematic | after extraction (`rc_fs`) |
|---|---|---|
| gain | 24.04 dB | 24.04 dB |
| unity-gain frequency | 240.1 MHz | 222.6 MHz |
| phase margin | 73.0° | 72.3° |

Before layout, Spectre and ngspice differ by at most 0.11 % in every quantity, at the corners tt, ss and ff.

## Models against ngspice

The reference is ngspice 45.2 with IHP's own files. The limits were set before the comparison, as relative differences:
1e-4 for operating point and DC, 1e-3 for AC, 5e-3 for transient.

| check | result |
|---|---|
| 113 device cases, each at 7 combinations of corner and temperature | 90 agree in everything; 23 agree in part, see below |
| statistical variables, each moved by one sigma | 138 for process and 99 for mismatch; largest difference 1.4e-5 |
| the five sections against IHP's corners | largest difference 1.4e-5 |
| Monte Carlo, 1000 runs | every spread within 2.1 standard errors of ngspice's |
| noise of MOS transistor, resistor and diode | largest difference 4e-7 |
| noise of a bipolar transistor without self-heating | largest difference 3e-5 |
| ring oscillator frequency at 7 corners, transient | largest difference 0.001 % |
| the same, periodic steady state against transient | largest difference 0.014 % |

The 23 cases that agree in part:

| cases | analysis | why |
|---|---|---|
| 11 | transient, not verified | ngspice's own result changes when its time step is halved; Spectre's does not |
| 7 | AC, not verified | bipolar transistors with self-heating: ngspice's AC contradicts the slope of its own DC curve |
| 2 | transient, differs by up to 3e-2 | `pnpMPA`: ngspice's base resistance follows the capacitive current |
| 1 | transient, differs by a factor of 12 | `npn13G2v` with four emitters, in saturation: ngspice does not converge to one result |
| 2 | AC, differs by 7e-3 | the ESD diodes: ngspice's AC contradicts the slope of its own DC curve |

- **The 11 cases** are bipolar transistors in saturation or reverse, and `isolbox`. The same happens in one or two of
  the 7 runs of three more cases, two long high-voltage MOS transistors and one `npn13G2l`. Those three count as
  agreeing, by their other runs.
- **The 7 cases** agree with self-heating off. They are compared at 27 °C only, because ngspice does not add the
  device's own temperature rise correctly at other temperatures.
- **`npn13G2v`:** in 5 of its 7 runs ngspice's own result is not stable. In forward operation the two agree.
- **Noise with self-heating** of the bipolar transistors is not verified. With self-heating off it agrees to 3e-5, once
  an error in ngspice's base resistance noise is removed.

## Known differences

From the KLayout version:

- **Terminal names** are the same in symbol and layout: `PLUS` and `MINUS` for resistors, `TIE` and `SUB` or `WELL` for
  taps, `C`, `B` and `E` for `pnpMPA`. The unnamed pin `XXX` of the inductor is `B`.
- **IHP's quirks are kept,** because the layouts are meant to be identical. Resistors with bends (`b` > 0) fail LVS in
  the original too, because layout and deck count the length differently. Inductors with too small a diameter are drawn
  larger than asked. The radio-frequency transistors keep a stray copy of their pin markers beside the device; the
  Virtuoso terminals sit on the right ones.

From the ngspice models:

- **Boltzmann constant:** Spectre's own bipolar models use a value 3e-5 smaller than ngspice's. The converted models
  shift the temperature by that amount, so that the currents agree.
- **`m` on `npn13G2`, `npn13G2l` and `npn13G2v`** multiplies the current. In IHP's file it has no effect on the current.
- **`mm_ok` is 1 everywhere,** as in IHP's symbols. With 0, IHP's resistor model adds the mismatch to the process
  spread.
- **Diodes:** Spectre has no model equal to ngspice's. `gen/sg13g2_diode.va` is one.

## Cell libraries and fill

- **Standard cells, I/O cells and memories:** [the comparison with IHP's files](cells.md#how-they-compare-with-ihps-files)
  has the numbers, and the cells that fail a check in IHP's own files too.
- **Fill:** [what was checked](fill.md#what-was-checked).

## Limits

The library does not have:

- a model for the inductors, or statistics for the antenna diodes; IHP's kit has none
- rules for Siemens' extraction tools (Calibre PEX, xACT) or Cadence's checkers (PVS, Pegasus)
- calculation of resistance, capacitance or size in the device dialogs
- evaluation of `pPar()` expressions in the netlist for LVS; the netlist contains them unchanged

Not covered by a test:

- the drawing of the symbols; their pins, parameters and netlists are tested
- the shapes of the 8 vias; the test only creates them
- design rules and LVS of 28 of the 30 memories; [their layouts are IHP's](cells.md#how-they-compare-with-ihps-files)
- layout differences below 2 nm, which the comparison accepts

## Run the tests

| target | what it checks |
|---|---|
| `make test` | `geometry`, `layout`, `lvs`, `netlist` and `sim` together; the targets below are run one by one |
| `make geometry` | the numbers and geometry functions of the layout cells' runtime, against values worked out by hand |
| `make layout` | every parameterised cell against IHP's, layer by layer |
| `make lvs` | layouts, schematics, terminals and transistors with several fingers, with KLayout |
| `make netlist` | 191 netlisted devices against instances written by hand; no difference |
| `make sim`, `make stat` | models against ngspice; noise, Monte Carlo, statistics, a ring oscillator |
| `make example example-check` | the ring oscillator in ADE Assembler against ngspice: 45 corners within 0.05 % |
| `make menu` | every item of the menu and the Calibre menu, in real Virtuoso windows, and that each message appears in a window |
| `make calibre` | Calibre DRC and LVS against KLayout |
| `make fill` | fill on the amplifier and on a small chip: DRC, density and LVS |
| `make cells-check` | the libraries of standard cells, I/O cells and memories, in seven checks |
| `make pex`, `make ota` | extraction; an amplifier from the drawing to the simulation after layout |
