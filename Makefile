# workflows-web's own targets. Same entrypoint as every repo (D63): `make` lists them. Pure
# config, no devcontainer: the linters are pinned and fetched by uvx, here and in CI alike.
SHELL := /bin/bash
.SHELLFLAGS := -euo pipefail -c
MAKEFLAGS += --no-builtin-rules --no-print-directory
.DEFAULT_GOAL := help
.PHONY: help lint repo-check repo-apply

help: ## list targets (`make` alone)
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | sed -E 's/:.*## /\t/' | expand -t 14

lint: ## actionlint + zizmor over the workflows and actions, the owner check and its tests (what CI runs)
	uvx --from actionlint-py==1.7.12.25 actionlint
	uvx zizmor==1.32.0 .github
	python3 tools/owner.py check
	python3 -m unittest discover -s tools -p 'test_*.py'

repo-check: ## diff GitHub's rulesets and settings against .github/ (read-only)
	@python3 tools/repo.py check

repo-apply: ## make GitHub's rulesets and settings match .github/ (admin)
	@python3 tools/repo.py apply
