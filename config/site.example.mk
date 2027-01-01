# This machine: the defaults. Put what differs into config/site.mk (NAME = value; not in version control); every value can also be given on the command line: make lib WORK=/big/disk
# folder for everything that is generated: the IHP checkout, the library, runs and results
WORK       ?= $(CURDIR)/work
IHP        ?= $(WORK)/upstream
# csh file that puts Virtuoso and Spectre on the path (and, for the Calibre targets, Calibre)
CADENCE_ENV ?= $(HOME)/cadence.csh
CALIBRE_ENV ?= $(HOME)/calibre.csh
# how to run a csh file where the Cadence tools work; a container or a remote command can stand before tcsh
EDA_SH     ?= tcsh -f
# open source programs; KLAYOUT_EDA is KLayout as Virtuoso sees it
KLAYOUT    ?= klayout
KLAYOUT_EDA ?= klayout
NGSPICE    ?= ngspice
OPENVAF    ?= openvaf-r
PYTHON     ?= python3
# Virtuoso or Spectre runs at a time (every run takes licences), threads of each Spectre run
SPECTRE_JOBS ?= 3
SPECTRE_THREADS ?= 4
NG_JOBS    ?= 16
# s, the longest a single Virtuoso session of build or example may take before it counts as hung
TIME_LIMIT ?= 1200
# a command in front of every Virtuoso session of `make ota` that waits for its turn, where licences are few: flock /some/file
QUEUE      ?=
# where the window tests run: a display people can watch, such as :1, with its authority file; empty = a hidden one
TEST_DISPLAY ?=
TEST_XAUTHORITY ?=
# Quantus (parasitic extraction)
QUANTUS_HOME ?= /opt/cadence/QUANTUS
# Magic, built with Tcl, at least the version that IHP's technology file asks for (comparison of the extraction)
MAGIC      ?= magic
# the command for Calibre inside Virtuoso's environment, for the menu test; a script that sets up Calibre and starts it will do
CALIBRE_EDA ?= calibre
