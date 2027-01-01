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
CONF = $(filter-out config/calibre.toml config/ota.toml,$(wildcard config/*.toml)) gen/conf.py
.PHONY: help fetch osdi gen geometry lib layout lvs netlist ahdl sim stat example example-check menu install project calibre pex ota test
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
$(WORK)/run/sim/ng/.spiceinit:   # the models compiled for both simulators, which make sim leaves behind; once is enough
	$(MAKE) sim
ota: lib $(WORK)/run/sim/ng/.spiceinit   ## a 5T OTA: drawings, test benches, DRC, LVS, extraction, simulation before and after layout; OTA="sheets" for one step
	bash example/ota.sh
test: geometry layout lvs netlist sim  ## everything that proves the port
install:         ## copy the tested library to $(WORK)/release
	sh test/install.sh
project:         ## a folder to start Virtuoso in, with an empty design library
	sh test/project.sh
