# Fill

A chip must have a minimum density on active, gate poly and every metal. Fill is what reaches it: small rectangles
without a function. The menu places them with IHP's own fill macros, in KLayout.

## Add fill to a layout

1. Open the layout and choose *IHP SG13G2 > Add fill...*. Choose the layers.
2. Two things appear in your library:
   - the cell `<cell>_fill`, which holds the fill shapes only
   - the view `layout_filled` of your cell: a copy of its layout with the fill placed in it
3. A window shows the density of each layer before and after, beside IHP's limits.
4. Open `layout_filled` and run DRC there. For LVS, the dialog takes the view from the window.
5. Extract and simulate again with `layout_filled`. **Fill adds capacitance** to the wires beside it, and in an extracted
   netlist each piece is a net of its own that floats.

Your layout is not changed. After you change it, add the fill again: the new fill replaces the old one. A cell or view of
the same name that the menu did not make stays as it is, and the menu says so.

To place the fill by hand, for example at the chip level, put an instance of `<cell>_fill` at the origin over the cell.

## What to expect

- **Fill the chip, not the blocks.** The limits hold for a finished chip: for the whole area, and for active and
  Metal1 to Metal5 also in each window of 800 x 800 µm. A block smaller than a window cannot pass or fail alone; its
  surroundings count too. Fill a block alone to see how much room it leaves, or to simulate it with realistic fill.
- **Keep-out areas:** draw the purpose `nofill` of a layer, or the layer `NoMetFiller` for all metals, over what must stay
  free, such as inductors, matched devices and sensitive wires.
- **Edge:** in a layout with a seal ring, fill goes up to the ring. Without one it stays 1.55 µm away from the edge of the
  block, so that two filled blocks can stand side by side.
- **Too low a density:** `config/fill.toml` holds the space between the metal squares, which IHP sets to 1.5 µm for
  Metal1 and Metal2, and to 2 µm for Metal3 to Metal5. Smaller values give more, and 0.42 µm is the smallest
  that the rules allow.
- **Density check in the DRC dialog with KLayout:** IHP's density deck takes the boundary shapes (189/0) of blocks for
  the area of the chip when there are any. The table of the fill does not.

## Without Virtuoso

```sh
klayout -b chip.gds -r SG13G2/klayout/fill.py -rd cell=chip -rd out=chip_fill.gds -rd table=density.txt
```

## What was checked

`make fill` adds fill to the example amplifier and to a chip of 900 x 900 µm with a seal ring and 100 amplifiers.

| check | result |
|---|---|
| shapes | rectangles on fill layers only, none on a no-fill area |
| DRC with KLayout and Calibre | no marks without fill, none with it |
| density rules on the chip | 15 fail without fill, none with it |
| LVS of the amplifier with fill, KLayout and Calibre | match |

| chip, density in % | Activ | GatPoly | Metal1 | Metal2 | Metal3 | Metal4 | Metal5 | TopMetal1 | TopMetal2 |
|---|---|---|---|---|---|---|---|---|---|
| before | 1.2 | 0.7 | 0.8 | 0.4 | 0.1 | 0.0 | 0.0 | 0.0 | 0.0 |
| after | 42.0 | 25.4 | 43.8 | 44.0 | 39.7 | 40.9 | 40.9 | 43.1 | 43.1 |
| allowed | 35 to 55 | 15 or more | 35 to 60 | 35 to 60 | 35 to 60 | 35 to 60 | 35 to 60 | 25 to 70 | 25 to 70 |

The amplifier is 11.0 x 16.7 µm: there is room for 18 rectangles, and it stays below the limit on six layers. One
extraction with Quantus by hand, typical corner, with and without them, gave 1 to 4 % more capacitance on its nets.

To check a layout of your own: `make fill FILL_GDS=chip.gds FILL_CELL=chip FILL_CDL=chip.cdl`; the netlist is optional.
