# Reproduction entry points. Tools install into $(PUFSFAD_TOOLS).
PUFSFAD_TOOLS ?= $(HOME)/.local/share/pufsfad-tools
PY := $(PUFSFAD_TOOLS)/venv/bin/python
export PUFSFAD_TOOLS

.PHONY: setup ns3 data test bench proofs netsim figures all
setup:                  ## install pinned toolchain, Python environment, NIST tool and cycle model
	bash scripts/setup_tools.sh
ns3:                    ## build ns-3.49 with the lorawan module (only to rerun the cross-check)
	bash scripts/setup_ns3.sh
data:                   ## download the SRAM corpus and pack it
	bash data/fetch.sh && cd experiments && $(PY) load_dataset.py
test:                   ## host build of the device code plus the test suite
	bash firmware/host/build_host.sh && $(PY) -m pytest -q tests
bench:                  ## cross-build for Cortex-M0+/M3/M4 and measure on the cycle model
	bash firmware/build.sh && bash simulator/build.sh && cd experiments && $(PY) e7_cycles.py && $(PY) e8_timing.py
proofs:                 ## prove every Tamarin model
	bash scripts/prove.sh
netsim:                 ## LoRaWAN simulations: ns-3 cross-check (cached runs), fixed cell, mobile gateway
	cd experiments && $(PY) e16_ns3_check.py && $(PY) e17_netsim_static.py && $(PY) e18_netsim_mobile.py && $(PY) e19_netsim_sensitivity.py && $(PY) make_netfigures.py
figures:                ## regenerate figures, numbers and schematics from results/
	cd experiments && $(PY) make_figures.py && $(PY) make_numbers.py && $(PY) make_netfigures.py && cd .. && $(PY) diagrams/diagrams.py
all:                    ## every experiment, proof, figure and number
	bash scripts/run_all.sh
