# IHP SG13G2 for Cadence Virtuoso. `make help` lists the targets; settings: config/site.mk (this machine), config/*.toml (the port).
SHELL := /bin/sh
-include config/site.mk
include config/site.example.mk
# (the variable KLAYOUT means something else to IHP's PyCells, hence KLAYOUT_BIN)
KLAYOUT_BIN = $(KLAYOUT)
unexport KLAYOUT
export WORK IHP CADENCE_ENV CALIBRE_ENV EDA_SH KLAYOUT_BIN KLAYOUT_EDA TEST_DISPLAY TEST_XAUTHORITY NGSPICE OPENVAF PYTHON SPECTRE_JOBS TIME_LIMIT SPECTRE_THREADS NG_JOBS CELLS QUANTUS_HOME MAGIC CALIBRE_EDA QUEUE OTA
PORT := $(CURDIR)
export PORT
G := $(WORK)/gen
CONF = $(filter-out config/calibre.toml config/ota.toml config/cells.toml,$(wildcard config/*.toml)) gen/conf.py
.PHONY: help fetch osdi gen geometry lib layout lvs netlist ahdl sim stat example example-check menu install project calibre pex ota test fill cells cells-stdcell cells-io cells-sram cells-check cells-xor cells-netlist cells-pins cells-verilog cells-lvs cells-drc cells-sim
.DELETE_ON_ERROR:

help:            ## this list
	@grep -hE '^[a-z-]+: .*##|^[a-z-]+:  *##' $(firstword $(MAKEFILE_LIST)) | sed 's/:.*##/\t/' | expand -t 16

fetch:           ## get IHP's Open PDK at the tested commit
	sh gen/fetch.sh
osdi: $(WORK)/osdi/.done      ## compile IHP's Verilog-A for ngspice
$(WORK)/osdi/.done: config/device_cases.toml gen/osdi.py
	$(PYTHON) gen/osdi.py $(IHP) $(@D) && touch $@
$(WORK)/params.json: test/ref_klayout.py config/kit.toml
	KLAYOUT=1 KLAYOUT_HOME=$(WORK)/klhome QT_QPA_PLATFORM=offscreen "$(KLAYOUT)" -b -r test/ref_klayout.py -rd up=$(IHP) -rd mode=params -rd out=$@
gen: $(G)/.done  ## generate technology, PCell code, symbols and models from IHP's files
$(G)/.done: $(WORK)/params.json $(CONF) $(wildcard gen/* runtime/*) test/cases.py test/place.il test/sch.il
	sh gen/gen.sh && touch $@
geometry:        ## the numbers and geometry functions of the PCell runtime against values worked out by hand
	sh test/geometry.sh
lib: $(WORK)/run/build/.done  ## build the library with Virtuoso, draw and netlist every test case
$(WORK)/run/build/.done: $(G)/.done test/build.sh docs/use.md NOTICE
	sh test/build.sh && touch $@
layout: lib      ## compare every PCell with IHP's, layer by layer
	sh test/layout.sh
lvs: layout         ## compare layouts and schematics with IHP's KLayout deck
	$(PYTHON) test/lvs.py $(CELLS)
netlist: lib     ## compare every netlisted device with a hand-written instance in Spectre
	sh test/spectre.sh
sim: gen osdi    ## compare the models with ngspice: OP, DC, AC, transient at the corners
	sh sim/run.sh
stat: sim        ## noise, Monte Carlo, every statistical variable, a ring oscillator with PSS
	$(PYTHON) sim/sigma.py && $(PYTHON) sim/check.py
ahdl: netlist    ## put the compiled Verilog-A into the library
	sh test/ahdl.sh
example: lib     ## the ring oscillator in ADE Assembler: nominal, PVT, Monte Carlo
	bash example/run.sh
example-check: example sim  ## the same in ngspice
	$(PYTHON) example/compare.py pvt && $(PYTHON) example/compare.py mc
menu: lib        ## the menu in a real Virtuoso on a hidden display
	bash test/menu.sh
calibre: lvs     ## Calibre DRC and LVS against IHP's KLayout decks
	$(PYTHON) calibre/drc_test.py && $(PYTHON) calibre/lvs_test.py
CORNERS ?=
pex: lib         ## parasitic extraction: wires of known resistance and capacitance; CORNERS="typ" for some of the corners
	$(PYTHON) calibre/pex_test.py $(CORNERS)
OTA ?= sheets layout benches check
$(WORK)/run/ota/ota.gds: $(WORK)/run/build/.done
	OTA="sheets layout" bash example/ota.sh
fill: lib $(WORK)/run/ota/ota.gds  ## fill on the amplifier and on a small chip: DRC, LVS, density; FILL_GDS=, FILL_CELL=, FILL_CDL= for a layout of your own
	$(PYTHON) test/fill.py
$(WORK)/run/sim/ng/.spiceinit:   # the models compiled for both simulators, which make sim leaves behind; once is enough
	$(MAKE) sim
ota: lib $(WORK)/run/sim/ng/.spiceinit   ## a 5T OTA: drawings, test benches, DRC, LVS, extraction, simulation before and after layout; OTA="sheets" for one step
	bash example/ota.sh
test: geometry layout lvs netlist sim  ## everything that proves the port
# the libraries of cells; config/cells.toml. A stamp for each library and for the files its checks read
R := $(WORK)/run/cells
ALL_CELLS = $(addprefix sg13g2_,stdcell io sram)
cells: cells-stdcell cells-io cells-sram  ## IHP's standard cells, input/output cells and static memories as libraries; TRIAL=1 for a few cells
cells-stdcell cells-io cells-sram: cells-%: $(R)/.sg13g2_%
$(R)/.sg13g2_%: $(WORK)/run/build/.done config/cells.toml $(filter-out cells/export.il,$(wildcard cells/*.il)) $(addprefix cells/,build.sh generate.py merge.py read.py draw.py symbols.py xschem.py sheet.py)
	sh cells/build.sh sg13g2_$* $(if $(TRIAL),,&& touch $@)
$(R)/check/%/.done: $(R)/.% cells/export.sh cells/export.il
	sh cells/export.sh $* && touch $@
CELL_FILES = $(ALL_CELLS:%=$(R)/check/%/.done)
cells-check: cells-xor cells-netlist cells-pins cells-verilog cells-lvs cells-drc cells-sim  ## everything that proves the libraries of cells
cells-xor: $(CELL_FILES)  ## their layouts against IHP's GDS files, layer by layer
	for l in $(ALL_CELLS); do QT_QPA_PLATFORM=offscreen KLAYOUT_HOME=$(WORK)/klhome "$(KLAYOUT)" -b -r cells/xor.py -rd library=$$l -rd gds=$(R)/check/$$l/vir.gds || exit 1; done
cells-netlist: $(CELL_FILES)  ## their schematics against IHP's netlists: devices, sizes, connections
	for l in $(ALL_CELLS); do $(PYTHON) cells/netlist.py $$l || exit 1; done
cells-pins: $(CELL_FILES)  ## pins, directions and size of all views against IHP's LEF and Verilog files
	for l in $(ALL_CELLS); do $(PYTHON) cells/pins.py $$l || exit 1; done
cells-verilog: cells  ## their Verilog views with Icarus Verilog
	for l in $(ALL_CELLS); do $(PYTHON) cells/verilog.py $$l || exit 1; done
cells-lvs: $(CELL_FILES)  ## LVS of the standard cells, the input/output cells and two memories
	for l in $(ALL_CELLS); do $(PYTHON) cells/lvs.py $$l || exit 1; done
cells-drc: $(CELL_FILES)  ## DRC of the standard cells, the input/output cells and two memories
	for l in $(ALL_CELLS); do $(PYTHON) cells/drc.py $$l || exit 1; done
cells-sim: $(CELL_FILES)  ## some cells in Spectre: logic, and the delay of an inverter against IHP's Liberty file
	sh cells/spectre.sh
install:         ## copy the tested library to $(WORK)/release, and the libraries of cells that are built
	sh test/install.sh && sh cells/install.sh
project:         ## a folder to start Virtuoso in, with an empty design library
	sh test/project.sh
