# One command per task. `make check` regenerates every result and compares.
PY ?= .venv/bin/python

.PHONY: setup test lint check results figures gate explain clean

setup:
	python3 -m venv .venv
	.venv/bin/pip install --disable-pip-version-check -r requirements.lock

test:
	$(PY) -m pytest -q

lint:
	$(PY) -m ruff check src tests scripts

# Regenerate all results, compare them with the committed ones, recompute the
# README numbers from the raw logs by a second script, and compare the README.
check:
	$(PY) -m pytest -q
	$(PY) scripts/run_all.py --check
	$(PY) scripts/recompute_from_logs.py
	$(PY) scripts/check_readme.py
	$(PY) scripts/checks.py claims
	$(PY) scripts/check_links.py

# Regenerate the committed results (use after an intended change, then review the diff).
results:
	$(PY) scripts/run_all.py --write
	$(PY) scripts/render.py --update

figures:
	$(PY) scripts/make_figures.py

# Example: make explain S=uart:flow_blocked   (make explain S=--list shows all scenarios)
explain:
	PYTHONPATH=src $(PY) -m selfx $(S)

# Example: make gate N=2
gate:
	PYTHON=$(PY) scripts/gate.sh $(N)

clean:
	rm -rf .pytest_cache .hypothesis .ruff_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
