# IHP SG13G2 for Cadence Virtuoso

IHP's open 130 nm bipolar CMOS (BiCMOS) process SG13G2 as a Cadence Virtuoso library, for designers who have Cadence
tools. The scripts here build it from the files of the IHP Open process design kit (PDK).

Status: [v0.1.0](CHANGELOG.md), tested with the tool versions in [Install](docs/install.md#tool-versions); maintained by
the repository owner. It is not an IHP product, and IHP has not checked it.

| | | |
|---|---|---|
| ![Library Manager](docs/images/library.png) | ![Kit menu](docs/images/menu.png) | ![Layouts of the active devices](docs/images/devices.png) |
| The library in Virtuoso | Checks and exports in one menu | Active devices as layout cells |
| ![Amplifier schematic](docs/images/ota-schematic.png) | ![Amplifier layout](docs/images/ota-layout.png) | ![DRC result](docs/images/drc.png) |
| Example amplifier: schematic | The same amplifier: layout | Design rule errors, marked in the layout |

![Recording: library, transistor form, design rule check, jump to an error](docs/images/demo.webp)

The recording is cut: the waits for Virtuoso and for the check are left out.

## Get started

You need Linux with Git, GNU make and tcsh, and Virtuoso, Spectre, KLayout, ngspice, OpenVAF and Python.
[Install](docs/install.md) gives the versions, and what Calibre and Quantus need. The library is not shipped: `make`
generates it from IHP's released files.

```sh
git clone https://github.com/NooriDan/ihp-sg13g2-virtuoso.git && cd ihp-sg13g2-virtuoso
cp config/site.example.mk config/site.mk    # then edit it: where the tools are on this machine
make fetch                                  # the IHP Open PDK at the tested commit
make lib ahdl                               # build the library and compile its Verilog-A models
make test                                   # compare layouts, netlists and models with IHP's
make install                                # copy the library to work/release/SG13G2
make project                                # a folder to start Virtuoso in, with a design library
cd work/project && tcsh -c 'source kit.sg13g2.csh; virtuoso &'
```

## What you get

| part | content |
|---|---|
| layout | 42 parameterised cells in SKILL++, 8 vias, technology file, stream map |
| schematic | 43 symbols with parameters; netlists for simulation and for layout versus schematic (LVS) |
| simulation | Spectre models with corners and Monte Carlo statistics |
| checks | design rule check (DRC) and LVS with Calibre or KLayout, from a menu in Virtuoso |
| extraction | resistance and capacitance of the wires, with Quantus |
| examples | a ring oscillator, and an amplifier from the drawing to the simulation after layout |

## Results

The reference is IHP's kit in KLayout and ngspice, not measured silicon. [Verification](docs/verification.md) explains
every difference.

| check | result |
|---|---|
| 229 layouts against IHP's cells | 228 identical, one within 2 nm |
| LVS of 194 cells, Calibre against KLayout | same verdict for 188 |
| 113 device cases, Spectre against ngspice | 90 agree in every analysis, 23 in part |
| ring oscillator at 45 corners, Spectre against ngspice | within 0.05 % |
| example amplifier | no DRC errors, LVS matches, in Calibre and in KLayout |

## Limits

- Not included: standard cells, input/output cells, static memory, metal fill, and a model for inductors.
- The extraction follows IHP's published layer stack. It is not calibrated against measurements.
- The port is tied to one commit of the IHP Open PDK.

[Limits](docs/verification.md#limits) has the full list.

## Documentation

- [Install](docs/install.md): tools, settings, build, common problems
- [Use the library](docs/use.md): design, check, extract and simulate
- [Verification](docs/verification.md): what was compared with IHP's kit, and the results
- [How it works](HOW-IT-WORKS.md): the parts and the folders
- [Contributing](CONTRIBUTING.md) and [Changelog](CHANGELOG.md)

## Getting help

File an [issue](https://github.com/NooriDan/ihp-sg13g2-virtuoso/issues) with the `make` target, its output and your tool
versions. Do not attach files from a commercial kit or a tool vendor.

## License

[MIT](LICENSE), except two files that follow IHP's and ngspice's code; [NOTICE](NOTICE) names them and their licenses.
The commercial tools need their own licenses.
