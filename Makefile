SHELL := /bin/bash
PYTHON := /opt/homebrew/bin/python3.12
VENV := .venv

# Docker Desktop Keychain workaround: processes started inside the DSH sandbox
# cannot read the macOS Keychain, so image pulls fail with "Keychain Error (-67674)".
# We point Docker at a credential helper that stores nothing (public registries only).
export DOCKER_CONFIG := $(CURDIR)/.docker
export PATH := $(CURDIR)/bin:$(PATH)

# One id per pipeline run, shared by every stage so logs can be joined on it.
# Override from the shell (or the launchd script) to group several make calls.
# Note: a simple assignment (:=) keeps the exported value clean; a recursive one
# (?) leaks a literal "$$" into child processes.
RUN_ID := $(if $(RUN_ID),$(RUN_ID),$(shell date -u +%Y%m%dT%H%M%SZ)-$(shell echo $$$$))
export RUN_ID

.PHONY: help init up down restart logs psql minio-console bucket ingest scrape scrape-dry load dbt-build dbt-test dbt-freshness dbt-docs venv install test lint fmt precommit clean

help: ## List available targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

init: ## Create .env and the sandbox-safe Docker config
	@test -f .env || (cp .env.example .env && echo "created .env")
	@mkdir -p .docker
	@printf '{"auths":{},"credsStore":"null"}' > .docker/config.json
	@ln -sfn "$$HOME/.docker/cli-plugins" .docker/cli-plugins

up: init ## Start Postgres + MinIO
	docker compose up -d
	@docker compose ps

down: ## Stop containers (data is kept)
	docker compose down

restart: down up ## Restart containers

logs: ## Tail container logs
	docker compose logs -f --tail=100

psql: ## Open a psql shell
	docker compose exec postgres psql -U $${POSTGRES_USER:-djm} -d $${POSTGRES_DB:-jobmarket}

bucket: ## Create the raw S3 bucket (run after make install)
	$(VENV)/bin/python -m ingestion.ensure_bucket

scrape: ## Crawl TopDev into MinIO raw zone (PAGES=20, DATE=today)
	$(VENV)/bin/python -m ingestion.scrape --pages $${PAGES:-20} $${DATE:+--date $$DATE}

scrape-dry: ## Show what a crawl would do, without network calls
	$(VENV)/bin/python -m ingestion.scrape --pages $${PAGES:-20} --dry-run

ingest: bucket scrape load dbt-build ## One-shot: bucket -> crawl -> load -> dbt

load: ## Load raw jobs into Postgres (DATE=YYYY-MM-DD or ALL=1)
	$(VENV)/bin/python -m ingestion.load $${DATE:+--date $$DATE} $${ALL:+--all}

dbt-build: ## Run all dbt models and tests
	cd dbt && ../$(VENV)/bin/dbt build --profiles-dir .

dbt-test: ## Run only the dbt tests
	cd dbt && ../$(VENV)/bin/dbt test --profiles-dir .

dbt-freshness: ## Check raw source freshness
	cd dbt && ../$(VENV)/bin/dbt source freshness --profiles-dir .

dbt-docs: ## Generate and serve dbt docs (Ctrl+C to stop)
	cd dbt && ../$(VENV)/bin/dbt docs generate --profiles-dir . && ../$(VENV)/bin/dbt docs serve --profiles-dir . --port 8081

venv: ## Create the Python 3.12 virtualenv
	test -d $(VENV) || $(PYTHON) -m venv $(VENV)

install: venv ## Install Python dependencies
	$(VENV)/bin/pip install --upgrade pip
	$(VENV)/bin/pip install -r requirements.txt -r requirements-dev.txt

test: ## Run tests
	$(VENV)/bin/pytest -q

lint: ## Lint with ruff
	$(VENV)/bin/ruff check .

fmt: ## Format with ruff
	$(VENV)/bin/ruff format .

precommit: ## Install git hooks
	PRE_COMMIT_HOME=$(CURDIR)/.cache/pre-commit $(VENV)/bin/pre-commit install
	PRE_COMMIT_HOME=$(CURDIR)/.cache/pre-commit $(VENV)/bin/pre-commit install-hooks

clean: ## Remove containers AND volumes (destructive)
	docker compose down -v

# The Airflow profile is opt-in; launchd remains the daily scheduler.
airflow-up: init ## Start Airflow separately from the daily launchd pipeline
	$(VENV)/bin/python scripts/airflow_init_env.py
	docker compose --profile airflow up -d --build

airflow-down: ## Stop Airflow without stopping the warehouse
	docker compose --profile airflow stop airflow-scheduler airflow-webserver airflow-postgres

metabase-init: ## Create private local credentials for Metabase
	$(VENV)/bin/python scripts/metabase_init.py

metabase-up: init metabase-init ## Start Metabase at localhost:3000
	docker compose --env-file .env --env-file .env.metabase --profile metabase up -d metabase

metabase-down: ## Stop Metabase without deleting its data
	docker compose --env-file .env --env-file .env.metabase --profile metabase stop metabase metabase-postgres

metabase-dashboard: ## Restore the dashboard after initial Metabase setup
	$(VENV)/bin/python scripts/metabase_dashboard.py

demo: ## Run an isolated three-record demo (Docker + Python 3.12)
	@test -x $(VENV)/bin/python || $(MAKE) install
	@(test -x $(VENV)/bin/dbt && $(VENV)/bin/python -c 'import boto3, psycopg, pydantic_settings' 2>/dev/null) || $(VENV)/bin/pip install -r requirements.txt -r requirements-dbt.txt
	$(VENV)/bin/python scripts/demo.py
