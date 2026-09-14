PY ?= python

# Load .env if present so credentials never live in shell history or the repo.
ifneq (,$(wildcard .env))
include .env
export
endif

.PHONY: setup manifest baseline agent eval report clean probe check test sandbox demo legacy-report verify

setup:
	$(PY) -m pip install -e ".[dev,azure]"

manifest:
	$(PY) -m killcount.manifest

baseline:
	$(PY) -m testguard generate $(PROJECT) --arm baseline $(ALLOW_CODE_UPLOAD)

agent:
	$(PY) -m testguard generate $(PROJECT) --arm testguard $(ALLOW_CODE_UPLOAD)

eval:
	$(PY) -m testguard evaluate $(PROJECT)

report:
	$(PY) -m testguard report $(RUN)

clean:
	@echo "Recorded evidence is never deleted automatically. Remove only the generated runs you intend to discard."

probe:
	$(PY) -m testguard doctor --probe

check:
	$(PY) -m testguard doctor

demo:
	$(PY) -m testguard demo

verify:
	$(PY) -m killcount.verify_claims

triage:
	@echo "Use TestGuard's investigate_survivor Copilot tool for restricted witness execution."

charts:
	$(PY) -m killcount.charts

PACE ?= 1.2
PROJECT ?= testguard.demo.json

test:
	$(PY) -m pytest tests -q

sandbox:
	$(PY) -m testguard sandbox-build

legacy-report:
	$(PY) -m killcount.report
