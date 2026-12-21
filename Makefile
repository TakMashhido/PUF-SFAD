# Reproduction entry points. Tools install into $(PUFSFAD_TOOLS).
PUFSFAD_TOOLS ?= $(HOME)/.local/share/pufsfad-tools
PY := $(PUFSFAD_TOOLS)/venv/bin/python
export PUFSFAD_TOOLS

.PHONY: setup data test bench proofs figures all
setup:                  ## install pinned toolchain, Python environment, NIST tool and cycle model
	bash scripts/setup_tools.sh
data:                   ## download the SRAM corpus and pack it
	bash data/fetch.sh && cd experiments && $(PY) load_dataset.py
test:                   ## host build of the device code plus the test suite
	bash firmware/host/build_host.sh && $(PY) -m pytest -q tests
bench:                  ## cross-build for Cortex-M0+/M3/M4 and measure on the cycle model
	bash firmware/build.sh && bash simulator/build.sh && cd experiments && $(PY) e7_cycles.py && $(PY) e8_timing.py
proofs:                 ## prove every Tamarin model
	bash scripts/prove.sh
figures:                ## regenerate figures, numbers and schematics from results/
	cd experiments && $(PY) make_figures.py && $(PY) make_numbers.py && cd .. && $(PY) diagrams/diagrams.py
all:                    ## every experiment, proof, figure and number
	bash scripts/run_all.sh
