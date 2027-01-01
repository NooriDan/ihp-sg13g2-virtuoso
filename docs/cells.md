# Standard cells, I/O cells and memories

IHP's open cell libraries as Virtuoso libraries. They are optional: the library `SG13G2` works without them, and they
need `SG13G2`, which holds the technology, the devices and the checks.

| library | content |
|---|---|
| `sg13g2_stdcell` | 84 standard cells for 1.2 V |
| `sg13g2_io` | 22 I/O cells: signal, analog and supply pads, corner, fillers; and the 23 blocks they are made of |
| `sg13g2_sram` | 30 SRAMs with one or two ports, 64 to 8192 words; and the 278 blocks they are made of |

Names of cells and pins are IHP's.

## Build and install

After [the library SG13G2](https://github.com/NooriDan/ihp-sg13g2-virtuoso/blob/main/docs/install.md#build-and-install) is built:

```sh
make cells          # about 6 minutes; or one of them: make cells-stdcell, cells-io, cells-sram
make install        # copies them beside SG13G2 in work/release
make project        # a new project folder has them in its cds.lib
```

For a project you already have, add the libraries you need to its `cds.lib`:

```text
DEFINE sg13g2_stdcell /path/to/sg13g2_stdcell
DEFINE sg13g2_io /path/to/sg13g2_io
DEFINE sg13g2_sram /path/to/sg13g2_sram
```

## Views

| view | what it is for |
|---|---|
| `symbol` | place the cell in a schematic. Gates have their usual shapes; supplies are pins of their own; memories have buses |
| `schematic` | transistors of `SG13G2`, for Spectre and for the LVS netlist |
| `layout` | IHP's layout, with pins |
| `abstract` | outline, pins and blocked areas from IHP's LEF file, for placement and routing |
| `functional` | IHP's Verilog model |

The blocks inside pads and memories have no `abstract` and no `functional` view. In `sg13g2_sram`, IHP's netlist and layout
are not divided in the same way: of its 481 cells, the 30 memories and 197 blocks have symbol, schematic and layout,
81 blocks have a symbol and a schematic but no layout, 172 cells have a layout only, and the wire resistor of the
netlists (`lvsres`) has only a symbol and its netlist views.

*Check and Save* gives warnings, and no errors, for 139 schematics: 4 standard cells, 16 pads and their blocks, 119 cells
of the memories. IHP's netlists leave these nets and pins open, for example the supplies of a filler, or the clock,
address and bit lines of a memory where its array ends; one pad (`sg13g2_IOPadVdd`) also has a dot on a crossing in IHP's drawing.

IHP's own files lie unchanged in the folder `ihp-files` of each library: `lef`, `lib` (timing, Liberty), `verilog`, `cdl`
and `doc`. Give a synthesis or place-and-route tool these files, for example
`sg13g2_stdcell/ihp-files/lib/sg13g2_stdcell_typ_1p20V_25C.lib`.

## Use the cells in a design

- **Supplies:** connect `VDD` and `VSS` of every standard cell. The pads have four supplies: `vdd` and `vss` for the
  core, `iovdd` and `iovss` for the pad side.
- **Substrate:** the pads use the global net `sub!`. In a test bench, tie it with *Add substrate tie* in the kit's menu.
- **Pads in LVS:** the pieces of the rails `iovdd` and `iovss` inside one pad join only when the ring of pads is closed.
- **Memories:** keep `A_DLY` (and `B_DLY`) at 1; IHP's Verilog model checks it. The supplies are `VDD!`, `VDDARRAY!` and
  `VSS!`.
- **Fill:** see [Fill](https://github.com/NooriDan/ihp-sg13g2-virtuoso/blob/main/docs/fill.md).

## How they compare with IHP's files

`make cells-check` runs all of these checks; each is also a target of its own. The full run takes about half an hour,
four minutes of it for the simulation of a whole memory.

| check | standard cells | I/O cells | memories |
|---|---|---|---|
| `cells-xor`: layouts equal IHP's GDS, shapes and labels | 84 of 84 | 45 of 45 | 30 of 30 |
| `cells-netlist`: schematics give IHP's netlist: devices, sizes, connections | 84 of 84 | 45 of 45 | 308 of 308 |
| `cells-pins`: pins, directions and size in every view agree with LEF and Verilog | 84 of 84 | 22 of 22 | 30 of 30 |
| `cells-verilog`: the Verilog view compiles alone | 84 of 84 | 22 of 22 | 30 of 30 |
| `cells-drc`: no design rule error, with KLayout and Calibre | 84 of 84 | 22 of 22 | 2 of 2 |
| `cells-lvs`, Calibre | 80 of 80 | 0 of 22; 21 of 22 in the second comparison | 2 of 2 |

What is behind the numbers:

- **Fillers:** four standard cells (`sg13g2_fill_*`) hold no device, so LVS has nothing to compare.
- **Pads in LVS:** no pad matches strictly, here or with IHP's own files and IHP's own KLayout deck. IHP's netlist lists
  the substrate contacts as squares and not all of them, and the rails of a pad are in pieces. The second comparison
  leaves substrate contacts and ports out and joins the rails by name.
- **`sg13g2_IOPadAnalog`** still differs then, by one connection in IHP's files: the body of a resistor is the n-well at
  `iovdd` in the layout, and `sub!` in the netlist. The check expects exactly this difference; any other fails.
- **Memories in DRC and LVS:** the smallest with one and with two ports; the others are not run. LVS is with Calibre. IHP marks pieces of wire as resistors, with one width in
  the netlist and others in the layout; the check takes them as wire. The KLayout deck does not match them, and not
  IHP's own files either.
- **Density:** the cells are checked without the density rules, which hold for a whole chip.
- **Left out:** 13 shapes on layer 235/4 in one memory; IHP's layer table does not have this layer.
- **Small differences inside IHP's files:** LEF calls `VDD` and `VSS` of `sg13g2_sdfbbp_1` inputs, and the outline of four
  memories begins 0.225 µm lower in GDS than in LEF.

The symbols and the generated schematics of the memories are this port's own; they are drawn from IHP's netlists. The
schematics of the standard cells and pads follow IHP's own drawings.

### In Spectre

`make cells-sim` simulates cells from the netlist that Virtuoso writes, typical corner.

- **Logic:** an inverter, a NAND gate, a flip-flop with reset, the 4 mA input/output pad with its level shifters and the
  input pad are right in every step. The smallest memory stores two words and gives them back.
- **Delay of `sg13g2_inv_1`** at an input slew of 0.174 ns, 1.2 V and 25 °C, against IHP's Liberty file. The schematic has
  no wires, which explains a part of the difference:

  | load | falling output | rising output |
  |---|---|---|
  | 1 fF | 50.1 ps, 0.7 % faster | 49.3 ps, 0.4 % faster |
  | 23.4 fF | 138.6 ps, 8.8 % faster | 149.6 ps, 7.1 % faster |
  | 39 fF | 173.2 ps, 11.7 % faster | 192.8 ps, 8.7 % faster |
  | 108 fF | 324.7 ps, 9.3 % faster | 383.1 ps, 5.6 % faster |

Take the timing for a digital design from the Liberty files, not from these schematics.
