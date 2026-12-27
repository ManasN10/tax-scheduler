SHELL := /bin/bash
-include .env
export
export COMPOSE_PROJECT_NAME := tax-scheduler
export PYTHONPATH := $(CURDIR)/api:$(CURDIR)
PY := uv run --no-sync
.PHONY: setup db scratch env verify lint types test race-test

env:
	@test -f .env || (sed "s/^SESSION_SECRET=.*/SESSION_SECRET=$$(openssl rand -hex 32)/" .env.example > .env && echo "Wrote .env")

db: env
	docker compose up -d --wait db

scratch: env
	docker compose up -d --wait scratch

setup: env
	uv sync --locked
	docker compose up -d --wait

lint:
	$(PY) ruff format --check .
	$(PY) ruff check .

types:
	$(PY) mypy

test: scratch
	$(PY) pytest

verify: lint types test

race-test: scratch
	$(PY) python -m scripts.race_test
