# Gauntlet-SEC developer commands. Works with uv (preferred) or plain venv + pip.
PYTHON_VERSION ?= 3.12
BASE_IMAGE     ?= gauntlet-base:py$(PYTHON_VERSION)
SANDBOXES      := notes_web devtool_cli
UV             := $(shell command -v uv 2>/dev/null)
VENV           := .venv
BIN            := $(VENV)/bin

.PHONY: setup install docker-base harbor click test test-sandbox golden package dashboard demo verify-release judge clean

## judge: isolated fresh-checkout unit/evidence checks and fresh T02 Harbor controls; FULL=1 checks all ten tasks
judge:
	python3 scripts/judge.py $(if $(filter 1,$(FULL)),--full,) $(if $(filter 1,$(NO_DOCKER)),--no-docker,)

## replay-native: reproduce the two-plan native-authoring funnel twice from saved responses and validations
replay-native:
	$(BIN)/python -m scripts.replay_native_campaign --out work/native-replay-$$(date -u +%Y%m%dT%H%M%S)-$$$$

## setup: install Gauntlet and Harbor, build the Docker base image
setup: install docker-base harbor

## harbor: Harbor CLI (pinned) as a uv tool; needs the docker compose and buildx plugins
harbor:
	@harbor --version 2>/dev/null | grep -q '^0\.25\.' || uv tool install --force "harbor==0.25.*"
	@docker buildx version >/dev/null 2>&1 || { echo "docker buildx plugin missing (brew install docker-buildx)"; exit 1; }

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

## verify-release: read-only final-package, upstream Git and recorded Harbor proof audit (no model calls)
verify-release:
	$(BIN)/python -m scripts.verify_pristine_release --out evidence/local-pristine-audit-$$(date -u +%Y%m%dT%H%M%S)-$$$$

## verify-extension: read-only ten-task extension and separate cohort audit
verify-extension:
	$(BIN)/python -m scripts.verify_enhanced_selection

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

## click: the compulsory target repository at the pinned release commit (8.5.1)
CLICK_SHA := cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
click:
	@test -d repos/click || git clone -q https://github.com/pallets/click.git repos/click
	git -C repos/click -c advice.detachedHead=false checkout -q $(CLICK_SHA)
	@git -C repos/click rev-parse HEAD

## dashboard: streamlit UI over evidence/ and tasks_out/
dashboard:
	$(BIN)/streamlit run gauntlet/dashboard/app.py

## package: harden shipped tasks, write Harbor tasks + twins, leak-check, run the oracle (phase 6)
package:
	$(BIN)/gauntlet package
	$(BIN)/gauntlet integrity-proof

## demo: the 5-minute judge demo (implemented in phase 9)
demo:
	$(BIN)/gauntlet demo

clean:
	rm -rf .pytest_cache .hypothesis work
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
