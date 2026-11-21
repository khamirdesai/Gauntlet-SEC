# Gauntlet-SEC developer commands. Works with uv (preferred) or plain venv + pip.
PYTHON_VERSION ?= 3.12
BASE_IMAGE     ?= gauntlet-base:py$(PYTHON_VERSION)
SANDBOXES      := notes_web devtool_cli
UV             := $(shell command -v uv 2>/dev/null)
VENV           := .venv
BIN            := $(VENV)/bin

.PHONY: setup install docker-base test test-sandbox golden demo clean

## setup: install Gauntlet and build the Docker base image
setup: install docker-base

## install: create .venv and install Gauntlet (editable)
install:
ifdef UV
	uv sync --python $(PYTHON_VERSION)
else
	python$(PYTHON_VERSION) -m venv $(VENV) && $(BIN)/pip install -q -e .
endif

## docker-base: base image for task environments and the validator
docker-base:
	docker build -f Dockerfile.base --build-arg PYTHON_VERSION=$(PYTHON_VERSION) -t $(BASE_IMAGE) .

## test: Gauntlet's own test suite (includes the golden kill matrix)
test:
	$(BIN)/pytest tests/

## test-sandbox: each practice repo's own suite, in its own venv
test-sandbox:
	@set -e; for r in $(SANDBOXES); do \
	  echo "== sandbox_repos/$$r"; \
	  cd sandbox_repos/$$r; \
	  if [ -n "$(UV)" ]; then \
	    uv venv -q --allow-existing --python $(PYTHON_VERSION) .venv && uv pip install -q -p .venv -e '.[test]'; \
	  else \
	    python$(PYTHON_VERSION) -m venv .venv && .venv/bin/pip install -q -e '.[test]'; \
	  fi; \
	  .venv/bin/pytest -q; \
	  cd - >/dev/null; \
	done

## golden: run the kit's golden kill matrix in place
golden:
	$(BIN)/python examples/golden_t4_archive/run_kill_matrix.py --reruns 5

## demo: the 5-minute judge demo (implemented in phase 9)
demo:
	$(BIN)/gauntlet demo

clean:
	rm -rf .pytest_cache .hypothesis work
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
