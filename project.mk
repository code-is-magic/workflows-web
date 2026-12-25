# This project's own make targets (seeded by template-core; ours to change).
# `workflows-check` is what this repository checked before it joined the template. It runs in the devcontainer and, for CI's `lint` job, straight on the runner.
HOST_TARGETS += workflows-check
STACK_CHECK += workflows-check

.PHONY: workflows-check
workflows-check: ## actionlint + zizmor over the reusable workflow and its action, the owner check and its tests
	uvx --from actionlint-py==1.7.12.25 actionlint
	uvx zizmor==1.32.0 .github
	python3 tools/owner.py check
	python3 -m unittest discover -s tools -p 'test_*.py'
