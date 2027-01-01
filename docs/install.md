# Install

Build the Virtuoso library `SG13G2` from the IHP Open PDK and install it on your machine.

## Before you begin

You need Linux and these programs. The last column says which targets need them.

| program | requirement | needed for |
|---|---|---|
| Virtuoso, Spectre, tcsh | see [Tool versions](#tool-versions) | everything |
| Git, GNU make | | everything |
| Python | 3.12 or newer; Pillow for `make menu` | everything |
| KLayout | 0.30, built with Ruby and with Python 3.11 or newer | everything |
| ngspice | 45 | `make test`, `make sim`, `make stat`, `make example-check`, `make ota` |
| OpenVAF reloaded (`openvaf-r`) | a current build; it needs glibc 2.38 | `make test`, `make sim`, `make stat`, `make example-check`, `make ota` |
| Calibre | see [Tool versions](#tool-versions) | `make calibre`, `make menu`, `make pex`, `make ota` |
| Quantus | see [Tool versions](#tool-versions) | `make pex`, `make ota` |
| Icarus Verilog | any; without it the check is left out | `make cells-verilog` |
| Magic | built with Tcl, 8.3.617 or newer | `make ota` |
| python-xlib; Xvfb, xauth and mcookie | the last three only when `TEST_DISPLAY` is empty | `make menu` |

- **KLayout:** IHP's rule decks need Ruby and its layout cells need Python. Some Linux packages lack one of the two.
- **OpenVAF:** the original OpenVAF 23.5.0 gives wrong results for some of the models. Use OpenVAF reloaded. On a system
  with an older glibc, start it with a newer loader.

### Tool versions

The port was tested with these two sets.

| | set 1 | set 2 |
|---|---|---|
| Virtuoso | ICADVM20.1 | IC23.1 |
| Spectre | 23.1 | 23.1 |
| Calibre | 2024.4 | 2024.1 |
| Quantus | 23.11 | 21.20 |
| KLayout | 0.30.0 | 0.30.5 |

## Build and install

![Recording: the seven steps, from the clone to a transistor in Virtuoso](images/install.webp)

The recording shows version 0.1.0, without the waits.

Get the source and go into its folder. Run every command of this page there.

```sh
git clone https://github.com/NooriDan/ihp-sg13g2-virtuoso.git
cd ihp-sg13g2-virtuoso
```

These are rough times, measured on one machine with one Virtuoso or Spectre run at a time:

| step | time |
|---|---|
| `make fetch` | 1 to 2 minutes, depending on the network |
| `make lib ahdl` | 6 minutes |
| `make layout`, the first part of `make test` | 10 seconds |
| `make install`, `make project` | below 10 seconds each |

1. Tell the scripts where your tools are.

   ```sh
   cp config/site.example.mk config/site.mk
   ```

   Edit `config/site.mk`. Every setting has a comment. `CADENCE_ENV` names a csh file that puts Virtuoso and Spectre on
   the path. `SPECTRE_JOBS` is how many Virtuoso or Spectre runs may work at the same time, and every run takes
   licenses: set it to 1 if licenses are few.

2. Get the IHP Open PDK at the tested commit, which is set in `config/kit.toml`.

   ```sh
   make fetch
   ```

3. Build the library in `work/run/build`, and compile the Verilog-A models into it.

   ```sh
   make lib ahdl
   ```

4. Compare the result with IHP's kit: layouts, LVS, netlists and models.

   ```sh
   make test
   ```

   Every test target prints `PASS` or `FAIL` lines and exits with an error when a check fails.

5. Close every Virtuoso session that has the library open, and copy it to `work/release/SG13G2`.

   ```sh
   make install
   ```

6. Make a folder to start Virtuoso in. It gets a `cds.lib`, a `.cdsinit`, an environment file and an empty design
   library.

   ```sh
   make project
   ```

7. Start Virtuoso.

   ```sh
   cd work/project && tcsh -c 'source kit.sg13g2.csh; virtuoso &'
   ```

   This command needs Virtuoso on this machine. If your tools run in a container or on another machine, so that you
   changed `EDA_SH` in `config/site.mk`, put the two commands into a csh file and start it the same way. The container
   must reach your display.

   ```sh
   cd work/project && printf 'source kit.sg13g2.csh\nvirtuoso\n' > start.csh
   <your EDA_SH command> start.csh &
   ```

   The Library Manager shows `SG13G2` and your design library. [Use the library](use.md) goes on from here.

The libraries of [standard cells, I/O cells and memories](cells.md) are optional. `make cells` builds them in about 6
minutes; run it before `make install`, which copies them too.

`make help` lists all targets, and [Verification](verification.md#run-the-tests) says what each test compares.

## Add the library to a project you already have

1. Add this line to your `cds.lib`:

   ```text
   DEFINE SG13G2 /path/to/SG13G2
   ```

2. The library loads its colours (`SG13G2/display.drf`) by itself. If you have a `display.drf` with colours of your own,
   merge the two: packets that are already there are kept.
3. Attach your design library to the technology library `SG13G2`.
4. To have the menu in the main window from the start, add this line to your `.cdsinit`. Without it the menu appears when
   you first open something of the library.

   ```lisp
   when(ddGetObj("SG13G2") techGetTechFile(ddGetObj("SG13G2")))
   ```

5. For the Calibre menu, set `CALIBRE_HOME` or `MGC_HOME` before you start Virtuoso.
6. Point Spectre at the compiled models; otherwise the first simulation compiles them, which takes about a minute.

   ```csh
   setenv SPECTRE_DEFAULTS "-ahdlshipdbdir=/path/to/SG13G2/models/ahdl"
   ```

   They are ready for the Spectre version that built them, on Linux. Another version compiles them again.

The parameterised cells load by themselves, also in `strmout` and `si`.

## Keep the library under version control

This source tree fits in Git. The built library holds large binary files that cannot be merged. A system that locks
files on checkout suits them, for example Perforce. There, give `models/ahdl` the file type modifier `+m`, which keeps
the file times. When they change, Spectre compiles the Verilog-A again.

## Common problems

| what you see | cause | what to do |
|---|---|---|
| `missing: ... (make lib)` | an earlier step has not run | run the target named in the brackets |
| `Python package 'psutil' not found!` during `make lib` and `make layout` | IHP's layout cells ask for this optional Python package, to find out which program runs them | nothing: the result is the same without it |
| `make project` says `... exists; left alone` | the project folder is there already | use it, or move it away |
| Spectre compiles Verilog-A at every first run | `SPECTRE_DEFAULTS` is not set, or the file times changed | set it as above; copy with `cp -p` |
| Spectre stops at `sg13g2_inductor` | the kit has no inductor model | [supply your own](use.md#simulate) |
| no *Calibre* menu | `CALIBRE_HOME` and `MGC_HOME` are not set | set one before you start Virtuoso |
