# Usage:  make all SYMBOL=BTCUSDT START=2025-01-01 END=2026-11-10
SYMBOL ?= BTCUSDT
START  ?= 2025-01-01
END    ?= 2026-11-10
ARGS    = --symbol $(SYMBOL) --start $(START) --end $(END)

.PHONY: install test lint plan collect analyze paper all
install:
	pip install -e ".[dev]"
test:
	python -m pytest -q
lint:
	ruff check .
plan:
	python -m stopwatch plan $(ARGS) --sizes
collect:
	python -m stopwatch collect $(ARGS)
analyze:
	python -m stopwatch analyze $(ARGS)
paper:
	python -m stopwatch paper
all: collect analyze paper
