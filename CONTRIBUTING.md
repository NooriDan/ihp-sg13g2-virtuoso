# Contributing

## Report a problem

File an [issue](https://github.com/NooriDan/ihp-sg13g2-virtuoso/issues) with the `make` target or menu item, its output,
and the versions of your tools. For a wrong result, add the smallest cell or netlist that shows it.

## Change something

1. Fork the repository and make a branch from `main`. Keep one subject in each branch.
2. Change the source, not the generated files. Settings go in `config/`, not in a script.
3. Run the tests that your change can affect:

   | you changed | run |
   |---|---|
   | layout cells or the technology file | `make layout lvs` |
   | symbols or netlisting | `make netlist lvs` |
   | models | `make sim stat` |
   | rule conversion | `make calibre` |
   | extraction | `make pex ota` |
   | the menu | `make menu` |
   | the fill | `make fill menu` |
   | the libraries of cells | `make cells-check` |

4. Add a test case when you fix a fault, so that it fails without your change.
5. Add one line under *Unreleased* in [CHANGELOG.md](CHANGELOG.md), and change the document that describes the
   behaviour.
6. Open a pull request. Say what changed, which tests you ran with which tool versions, and what you could not run.

The maintainer reviews and merges. If you have no license for one of the tools, say so in the pull request.

## What must not go in

- files or values from a kit under an NDA; that includes IHP's own Cadence kit
- files, manuals or example code of Cadence, Siemens or another tool vendor
- files with your license servers, host names or paths; they belong in `config/site.mk`, which Git ignores

## License of your contribution

Contributions are under the [MIT License](LICENSE). A change to one of the two files named in [NOTICE](NOTICE) is
under that file's license. Say so when you take code from somewhere else, and name its license.
