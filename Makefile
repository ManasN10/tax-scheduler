SHELL := /bin/bash
-include .env
export
export COMPOSE_PROJECT_NAME := tax-scheduler
export PYTHONPATH := $(CURDIR)/api:$(CURDIR)
PY := uv run --no-sync
.PHONY: setup env db scratch build api demo dev verify lint types test e2e race-test load-test \
	simulate readme recording release-check clean-data

env:
	@test -f .env || (sed "s/^SESSION_SECRET=.*/SESSION_SECRET=$$(openssl rand -hex 32)/" .env.example > .env && echo "Wrote .env")

db: env
	docker compose up -d --wait db

scratch: env
	docker compose up -d --wait scratch

setup: env ## Packages, browser and databases
	uv sync --locked
	cd web && npm ci --no-audit --no-fund
	@test -n "$$CHROME_PATH" || (cd web && npx playwright install chromium)
	docker compose up -d --wait

build:
	cd web && VITE_API_URL= npx vite build --logLevel warn

api: ## Regenerate the typed client after the API changes
	$(PY) python -m scripts.openapi
	cd web && npm run -s api

demo: db build ## Start everything with the sample clinic loaded
	$(PY) python -m scripts.demo

dev: db ## API and web app, both reloading as you edit
	$(PY) alembic upgrade head
	trap 'kill 0' EXIT; $(PY) uvicorn app.main:app --reload --reload-dir api --port $(API_PORT) & cd web && npx vite

lint:
	$(PY) ruff format --check .
	$(PY) ruff check .
	cd web && npm run -s lint

types:
	$(PY) mypy
	$(PY) python -m scripts.openapi --check
	cd web && npm run -s api -- --check && npm run -s types

test: scratch
	$(PY) pytest

e2e: scratch build
	cd web && npm run -s e2e

verify: lint types test e2e ## Lint, types, API and property tests, browser tests, axe

race-test: scratch ## 100 parallel bookings, 20 rounds
	$(PY) python -m scripts.race_test

load-test: scratch ## 20 seconds of mixed traffic
	$(PY) python -m scripts.load_test

simulate: ## Policy study and report
	$(PY) python -m sim.report
	$(PY) python -m scripts.readme

readme:
	$(PY) python -m scripts.readme

recording: scratch build ## Remake docs/demo.gif
	$(PY) python -m scripts.recording

release-check: scratch ## Fresh clone, full verify, README numbers, secrets scan
	$(PY) python -m scripts.release_check

clean-data:
	$(PY) python -m scripts.clean_data
