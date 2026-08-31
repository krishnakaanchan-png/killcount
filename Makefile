PY := ./.venv/bin/python

# Load .env if present so credentials never live in shell history or the repo.
ifneq (,$(wildcard .env))
include .env
export
endif

.PHONY: setup manifest baseline agent eval report clean probe check

setup:
	python3 -m venv .venv
	./.venv/bin/pip -q install --upgrade pip
	./.venv/bin/pip -q install -r requirements.txt

manifest:
	$(PY) -m killcount.manifest

baseline:
	$(PY) -m killcount.run_eval --arm baseline

agent:
	$(PY) -m killcount.run_eval --arm agent

eval:
	$(PY) -m killcount.run_eval --arm both

report:
	$(PY) -m killcount.report

clean:
	rm -rf runs/latest trajectories/latest

probe:
	$(PY) -m killcount.client

check:
	@test -n "$(KILLCOUNT_API_KEY)$(ANTHROPIC_API_KEY)" || (echo "no API key: copy .env.example to .env and fill it in" && exit 1)
	@echo "endpoint: $(if $(KILLCOUNT_BASE_URL),$(KILLCOUNT_BASE_URL),https://api.anthropic.com)"
	@echo "model:    $(if $(KILLCOUNT_MODEL),$(KILLCOUNT_MODEL),claude-opus-5)"
	@echo "key:      set"

demo:
	$(PY) -m killcount.demo --module pagination --pace $(PACE)

verify:
	$(PY) -m killcount.verify_claims

triage:
	$(PY) -m killcount.run_triage --arm agent

charts:
	$(PY) -m killcount.charts

PACE ?= 1.2
