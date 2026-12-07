.DEFAULT_GOAL := help

# NOTE:
# Every third-party tool runs through the project's own locked environment.
#
# A bare `ruff` or `pytest` resolves to whatever the shell happens to offer, and a run against a global Ruff and ty
# below the floors this manifest declares reports green while proving nothing.
#
# `--locked` also fails when `uv.lock` no longer describes the manifest, so the gate cannot pass on a lock that is out
# of date.
RUN := uv run --locked

# NOTE:
# The checkers run through `$(RUN)` for the interpreter, not for a package.
#
# They import nothing outside the standard library, but they do need the language version the manifest requires, and a
# bare `python3` can be older than that.
CHECK := $(RUN) python3 tools/check_conventions.py

CHECK_COMMIT := $(RUN) python3 tools/check_commit_message.py

# NOTE:
# The Markdown the checker reads: everything a person reads, in reading order, except `data/reference/ATTRIBUTION.md`,
# which reproduces licensors' own wording.
#
# `NOTICE` is prose too, but it has no extension, so the checker would read it as Python; it is reviewed by hand.
PROSE := README.md SECURITY.md docs data/corpus/README.md

# NOTE:
# The rest of what the checker reads: the notebook, cell by cell, and the record of downloaded artifacts with the
# files that could download one, which §6 of the standard reaches.
NOTEBOOKS := notebooks

SUPPLY_CHAIN := SHA256SUMS Makefile Dockerfile docker-compose.yml .github/workflows

# NOTE:
# Where the standard's own checkout lives, for the optional drift check.
#
# Make takes `HOME` from the environment, so the default names the same place for every user without naming a user,
# and `CONVENTIONS=path` points the check at any other checkout.
CONVENTIONS ?= $(HOME)/Projects/engineering-conventions

# NOTE:
# The commit of the standard the vendored files were copied from, the one its v1.2.0 tag names.
#
# A commit rather than the tag, because a tag can be moved and a commit cannot: the drift check compares the vendored
# files with exactly these bytes, whatever the checkout or its tags have moved on to.
CONVENTIONS_REF := 2ef4f1805ae9260bbe0a15dc354a4d00e68be8bb

# WARN:
# The secret scanner is the one gate tool the locked environment cannot hold: gitleaks is a Go program with no Python
# distribution, so it is installed beside uv, from its release archive or a package manager, and found on `PATH`.
#
# The version is held here, and in `ci.yml`, because another release brings another default rule set, and the same
# history could then pass on one machine and fail on another.
GITLEAKS ?= gitleaks

GITLEAKS_VERSION := 8.30.1

GITLEAKS_RELEASE := https://github.com/gitleaks/gitleaks/releases/tag/v$(GITLEAKS_VERSION)

.PHONY: help setup nltk-data model format format-check lint typecheck conventions test test-integration \
	test-installed secrets verify check-commits drift hooks build example-report up up-full down reset demo

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  %-18s %s\n", $$1, $$2}'

setup: ## Create the environment this gate runs in
	uv sync --locked

# NOTE:
# CI runs this target for the NLTK data alone, before the gate, in a home where `wordwinnow setup` has never run.
#
# `doctor` installs the data and then checks the reference lists too, so it is pointed at the checkout's own copies,
# the ones the tests read, rather than at the user data directory, which only `wordwinnow setup` fills.
nltk-data: ## Download the NLTK corpora the linguistic adapters need
	WORDWINNOW_REFERENCE_LISTS_DIR=data/reference $(RUN) wordwinnow doctor --install-nltk-data

model: ## Set up the NLTK data, the reference lists, and the level model, as `wordwinnow setup` does
	$(RUN) wordwinnow setup

format: ## Apply formatting
	$(RUN) ruff format .

format-check: ## Check formatting without changing files
	$(RUN) ruff format --check .

lint: ## Run the linter
	$(RUN) ruff check .

typecheck: ## Run the type checker
	$(RUN) ty check

conventions: ## Run the vendored checker, positive control first
	$(CHECK) --self-test
	$(CHECK) $(PROSE) $(NOTEBOOKS) wordwinnow tests stack release $(SUPPLY_CHAIN)

test: ## Run the tests that need no backing service
	$(RUN) pytest -m "not integration and not live and not installed"

test-integration: ## Run the tests that need the backing services (`make up` first)
	$(RUN) pytest -m integration

# NOTE:
# The install resolves the dependencies afresh and never from `uv.lock`, because a learner's `uv tool install` does,
# so this proves the wheel with the dependencies a learner would get today, which the locked suite cannot.
test-installed: ## Install the built wheel as a learner does, in a temporary home, and analyze offline (needs the network)
	$(RUN) pytest -m installed

# NOTE:
# The scan reads what Git holds, every commit and the staged changes, and never the working tree: an ignored `.env` is
# where a developer may legitimately keep the key, and only what Git holds can be pushed.
#
# Every finding is redacted, so the scan cannot print the secret it reports.
#
# The positive control runs first: one planted key, in no file, that this project's own rule must report, so a rule
# that stopped matching, or a configuration gitleaks stopped reading, fails here instead of passing as a clean scan.
secrets: ## Scan every commit and the staged changes for leaked secrets, positive control first
	@$(GITLEAKS) version 2> /dev/null | grep -qx '$(GITLEAKS_VERSION)' \
		|| { echo "  gitleaks $(GITLEAKS_VERSION) is needed on PATH: $(GITLEAKS_RELEASE)"; exit 1; }
	@printf 'WORDWINNOW_NYT_API_KEY=%s\n' "$$(printf 'positive-control-%s' 0000000000)" \
		| $(GITLEAKS) stdin --config .gitleaks.toml --no-banner --no-color --redact --verbose 2>&1 \
		| grep -q 'wordwinnow-nyt-api-key' \
		|| { echo "  FAIL: the secret scan did not report a planted key"; exit 1; }
	@echo "  ok    the secret scan reports a planted key"
	@if ! git rev-parse --is-inside-work-tree > /dev/null 2>&1; then \
		echo "  no Git repository yet: no commit and nothing staged to scan"; \
	else \
		if git rev-parse --verify --quiet HEAD > /dev/null; then \
			$(GITLEAKS) git --redact --no-banner --log-opts=--all . || exit 1; \
		fi; \
		$(GITLEAKS) git --staged --redact --no-banner . || exit 1; \
	fi

verify: format-check lint typecheck conventions test secrets ## Everything the gate can prove, in one shot

check-commits: ## Check the messages of the commits not yet on origin/main
	@for commit in $$(git rev-list origin/main..HEAD 2>/dev/null || git rev-list HEAD); do \
		git log -1 --pretty=%B $$commit | $(CHECK_COMMIT) - || exit 1; \
	done

drift: ## Prove the vendored files match the standard at its pinned commit (CONVENTIONS=path)
	@git -C "$(CONVENTIONS)" rev-parse --verify --quiet "$(CONVENTIONS_REF)^{commit}" > /dev/null 2>&1 \
		|| { echo "  no checkout of the standard holding $(CONVENTIONS_REF) at $(CONVENTIONS); pass CONVENTIONS=path"; \
		exit 1; }
	@for pair in vendor/tools/check_conventions.py:tools/check_conventions.py \
		vendor/tools/check_commit_message.py:tools/check_commit_message.py vendor/taplo/taplo.toml:.taplo.toml; do \
		git -C "$(CONVENTIONS)" show "$(CONVENTIONS_REF):$${pair%%:*}" | diff -u - "$${pair#*:}" || exit 1; \
	done
	@echo "  the vendored files match $(CONVENTIONS) at $(CONVENTIONS_REF)"

hooks: ## Point this clone at the repository's Git hooks
	git config core.hooksPath .githooks

build: ## Build the wheel and the source distribution into dist/
	uv build

# NOTE:
# The program installs the wheel it builds from this tree as the README says, so it needs `uv`, the network, and a
# tree in the state a release candidate is in: the version and the README's tags set, and the version commit not yet
# made.
example-report: ## Write docs/example-report.md from the wheel built here (needs the network)
	$(RUN) python3 release/example_report.py

# NOTE:
# Both targets first write the stack's generated passwords into `.env`, where they are absent, and then check what
# Compose would start, override files and `COMPOSE_FILE` included: nothing starts if a port would be published beyond
# this host's loopback interface, if a service would use the host's network, if a network setting is one the check
# cannot confirm keeps the stack on its own network, or if Compose cannot resolve its configuration, which leaves the
# check no input.
#
# The `full` profile makes `up` check the whole stack too, though it starts the stores alone.
up: ## Start the backing services (postgres, redis, kafka, clickhouse)
	$(RUN) python3 stack/credentials.py
	docker compose --profile full config --format json | $(RUN) python3 stack/publication.py
	docker compose up -d --wait postgres redis kafka clickhouse

up-full: ## Start everything, including the application services and observability
	$(RUN) python3 stack/credentials.py
	docker compose --profile full config --format json | $(RUN) python3 stack/publication.py
	docker compose --profile full up -d --build --wait
	@echo "Grafana is at http://localhost:3000, user admin, its password on the GRAFANA_ADMIN_PASSWORD line of .env"

# NOTE:
# `down` keeps the named volumes, so the analyses, the queue, the dictionary cache, the facts, and the traces outlive
# it, and removes only the anonymous volumes the Prometheus and Kafka images declare for themselves, which a new
# container never reattaches and which would otherwise pile up: Prometheus's samples, which the stack does not keep
# between runs, and two that Kafka leaves empty.
down: ## Stop and remove every container, keeping the named volumes and their data
	docker compose --profile full rm --stop --force --volumes
	docker compose --profile full down

# WARN:
# `reset` deletes every volume of the stack and the data in it, so it does nothing unless `CONFIRM=1` asks for it.
reset: ## Stop everything and delete every volume and its data, with CONFIRM=1
	@if [ "$(CONFIRM)" != "1" ]; then \
		echo "make reset deletes the analyses, the queue, the dictionary cache, the facts, and the traces"; \
		echo "run make reset CONFIRM=1 to delete them"; \
		exit 2; \
	fi
	docker compose --profile full down -v

demo: ## Analyze the sample story locally, without the dictionary
	$(RUN) wordwinnow analyze data/corpus/a-scandal-in-bohemia.txt --level A2 --no-dictionary
