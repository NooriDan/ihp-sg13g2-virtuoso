# IHP SG13G2 for Cadence Virtuoso

Scripts that build a Cadence Virtuoso library of IHP's open 130 nm bipolar CMOS (BiCMOS) process SG13G2, for designers
who have Cadence tools and want to use the open process design kit (PDK).

Status: works with the tool versions listed in [Install](docs/install.md#tool-versions); maintained by the repository
owner; no release yet. It is not an IHP product, and IHP has not checked it.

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

Standard cells, input/output cells, static memory, metal fill and an inductor model are not included.
[Limits](docs/verification.md#limits) has the full list.

## What is here

| directory | what it holds |
|---|---|
| [`config/`](config/) | what is ported, checked and tolerated; `site.example.mk` holds the settings of one machine |
| [`gen/`](gen/) | the generators: IHP's files in, Virtuoso and Spectre files out |
| [`runtime/`](runtime/) | the SKILL code that ships inside the library, with the menu |
| [`calibre/`](calibre/) | the converter for DRC and LVS rules, the extraction, and their tests |
| [`sim/`](sim/) | the comparison of the models with ngspice |
| [`test/`](test/) | the build and the tests of layouts, netlists and the menu |
| [`example/`](example/) | a ring oscillator and a five-transistor amplifier, from drawing to simulation |
| [`docs/`](docs/) | the guides: install, use, verification |
| [`LICENSES/`](LICENSES/) | the license texts that [NOTICE](NOTICE) refers to |

## How we work

- IHP's files are the reference. The generators read the values from them; the few that are not there in a readable form
  are in `config/`. Nobody edits a generated file.
- What is ported, checked and tolerated is set in `config/`, not in the scripts.
- Every `make` test ends with an error when a check fails.
- A difference from IHP's kit is fixed, or listed with its reason in [Verification](docs/verification.md).

## Documentation

- [Install](docs/install.md): tools, settings, build, common problems
- [Use the library](docs/use.md): design, check, extract and simulate
- [Verification](docs/verification.md): what was compared with IHP's kit, the results, the limits
- [How it works](HOW-IT-WORKS.md), [Contributing](CONTRIBUTING.md), [Changelog](CHANGELOG.md)

## Getting help

File an [issue](https://github.com/NooriDan/ihp-sg13g2-virtuoso/issues) with the `make` target, its output and your tool
versions. Do not attach files from a commercial kit or a tool vendor.

## License

[MIT](LICENSE), except two files that follow IHP's and ngspice's code; [NOTICE](NOTICE) names them and their licenses.
The commercial tools need their own licenses.
