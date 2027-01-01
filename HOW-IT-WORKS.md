# IHP SG13G2 for Cadence Virtuoso: how it works

`KIND: how it works`

The generators read the files of the IHP Open PDK and write what Cadence and Siemens tools need. Virtuoso then builds
the library from that, and the tests compare it with IHP's originals. `make lib ahdl` builds it and `make install`
copies it; the [README](README.md) has all steps.

## Flow

```mermaid
flowchart LR
  P[IHP Open PDK] --> G[generators]
  C[config: what is ported] --> G
  G --> F[technology file, cell code,<br>symbols, models]
  F --> V[Virtuoso builds the library]
  R[runtime SKILL code] --> V
  P --> K[rule converter] --> V
  V --> T[tests]
  P -->|reference| T
  T -->|pass| I[installed library]
```

## Parts

| part | its one job |
|---|---|
| `config/*.toml` | names what is ported, checked and tolerated; `gen/conf.py` reads it |
| `config/site.mk` | says where the tools of this machine are; not in version control |
| `gen/fetch.sh`, `gen/gen.sh` | get IHP's files; run the generators |
| `gen/py2skill.py` | translates IHP's layout cells from Python to SKILL++ |
| `gen/tech.py`, `gen/views.py` | write the technology file and the symbols with their parameters |
| `gen/models.py` | converts the ngspice models to Spectre; `gen/sg13g2_diode.va` is the diode model |
| `gen/settings.py` | hands `config/` to the SKILL code and copies IHP's files, with the small changes listed in `config/kit.toml` |
| `gen/build.il`, `gen/viewlib.il` | build the library in Virtuoso and draw its symbols |
| `gen/osdi.py` | compiles IHP's Verilog-A for ngspice, for the comparison only |
| `runtime/libInit.il` | loads the cell code when the library is opened |
| `runtime/cni.ils`, `runtime/viastack.ils` | what the translated layout cells call, and the one cell written by hand |
| `runtime/menu.ils`, `runtime/callbacks.il` | the menu, and the parameter and netlist functions |
| `runtime/fill.py` | runs IHP's fill macros in KLayout and measures the density; the menu calls it |
| `cells/merge.py`, `cells/generate.py` | read IHP's files of the cell libraries: one GDS file for each library, and the data for symbols, schematics and abstracts |
| `cells/draw.py`, `cells/symbols.py`, `cells/xschem.py`, `cells/sheet.py` | the shapes of the symbols; IHP's drawings; drawings made from a netlist |
| `cells/build.il`, `cells/build.sh` | build a library of cells in Virtuoso |
| `cells/*.py`, the rest | compare the libraries of cells with IHP's files |
| `calibre/convert.rb`, `calibre/decks.rb` | run IHP's KLayout decks with a recorder and write Calibre rules from the record |
| `calibre/library.py` | puts the Calibre rules into the library |
| `calibre/source.py`, `calibre/run.py` | prepare the schematic for Calibre and run it from the menu |
| `calibre/stack.py`, `calibre/pex.py` | turn IHP's layer stack into a Quantus process, and extract |
| `example/` | a ring oscillator and an amplifier, from drawing to simulation |
| `sim/`, `test/`, `calibre/*_test.py` | compare the result with IHP's files |

## The two conversions that carry the most risk

- **Layout cells:** the translator parses IHP's Python and writes one SKILL++ function for each function. An unsupported
  construct stops the build. `make layout` then compares the drawn shapes layer by layer.
- **Rule decks:** the converter does not parse the decks. It runs them in KLayout with an object in place of the layer
  engine, which records every operation and writes it as Calibre rules. `make calibre` compares the marks of both tools
  on IHP's test layouts.

## Where things are

| what | where |
|---|---|
| everything generated | `$WORK`, by default `work/` in this folder |
| the IHP checkout | `$IHP`, by default `$WORK/upstream` |
| the library under test, the installed one | `$WORK/run/build/SG13G2`, `$WORK/release/SG13G2` |
| the libraries of cells, their checks | `$WORK/run/cells/<library>`, `$WORK/run/cells/check/<library>` |

## Limits

- The port is tied to one commit of the IHP Open PDK. A newer commit can need changes in `config/` and the generators;
  the build stops where a text it expects is gone.
- A full test needs Cadence and Siemens licenses, so no public service runs it.
- What the library itself does not cover is in [Verification](docs/verification.md#limits).
