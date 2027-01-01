PY ?= python3
CONFIG ?= configs/default.json
OUT ?= reports/latest

.PHONY: help install test check run demo clean

help:
	@echo "make install   install the package with dev extras"
	@echo "make test      run the test suite"
	@echo "make run       run the full matrix and write $(OUT)"
	@echo "make demo      run the matrix on the sample corpus and rebuild demo/index.html"
	@echo "make check     print what is installed, which gates resolve, what is stubbed"
	@echo "make clean     remove caches and local reports"

install:
	$(PY) -m pip install -e ".[dev]"

test:
	$(PY) -m pytest

check:
	$(PY) -m btm check

run:
	$(PY) -m btm run --config $(CONFIG) --out $(OUT)

demo:
	$(PY) scripts/build_demo.py

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache build dist reports/latest reports/local
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
