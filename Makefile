# DPDP Lens developer commands. Run `make help` for the list.
#
# Quick start (Docker only):   make up      -> http://localhost:5173
# Behind a TLS-intercepting proxy:
#   make up COMPOSE="docker compose -f docker-compose.yml -f docker-compose.sandbox.yml"

SHELL := /bin/sh
COMPOSE ?= docker compose
PYTHON ?= python3
API_VENV ?= apps/api/.venv
PY := $(API_VENV)/bin/python
HF_IMAGE ?= dpdp-lens-space
# Extra flags for `docker build` (e.g. --network host --secret id=extra_ca,src=ca.crt)
DOCKER_BUILD_FLAGS ?=

# Host ports: environment first, then .env, then the defaults.
env_value = $(shell sed -n 's/^$(1)=//p' .env 2>/dev/null | tail -n 1)
WEB_PORT ?= $(or $(call env_value,WEB_PORT),5173)
MAILPIT_UI_PORT ?= $(or $(call env_value,MAILPIT_UI_PORT),8025)
N8N_PORT ?= $(or $(call env_value,N8N_PORT),5678)

# Settings for `make dev-api` (API on the host, databases from `make infra`).
DEV_DATABASE_URL ?= postgresql+psycopg://yugabyte:yugabyte@localhost:5433/yugabyte
DEV_REDIS_URL ?= redis://localhost:6379/0

.DEFAULT_GOAL := help
.PHONY: help env up down clean logs ps seed infra setup test test-api test-web eval lint \
        dev-api dev-web hf-build hf-run

help: ## Show this help
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z_-]+:.*## / {printf "  %-10s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

.env:
	$(PYTHON) scripts/init_env.py

env: ## Create .env from .env.example with fresh secrets (keeps an existing .env)
	$(PYTHON) scripts/init_env.py

up: .env ## Build and start the whole stack (web, api, worker, YugabyteDB, Redis, n8n, Mailpit)
	@$(PYTHON) scripts/init_env.py --check
	$(COMPOSE) up --build -d
	@sh scripts/wait_for.sh "http://localhost:$(WEB_PORT)/healthz" 600
	@sh scripts/wait_for.sh "http://localhost:$(WEB_PORT)/api/health" 900
	@echo ""
	@echo "  DPDP Lens   http://localhost:$(WEB_PORT)"
	@echo "  Mailpit     http://localhost:$(MAILPIT_UI_PORT)"
	@echo "  n8n         http://localhost:$(N8N_PORT)"
	@echo "  DPDP Lens is a compliance aid, not legal advice."

down: ## Stop the stack (keeps the database volume)
	$(COMPOSE) down

clean: ## Stop the stack and delete its volumes (database, n8n data)
	$(COMPOSE) down --volumes

logs: ## Follow logs (one service: make logs s=api)
	$(COMPOSE) logs -f --tail=200 $(s)

ps: ## Show service status and health
	$(COMPOSE) ps

seed: ## Seed the SAMPLE organisation into the running stack
	$(COMPOSE) exec api python -m app.cli seed

infra: .env ## Start only YugabyteDB, Redis and Mailpit (for make dev-api)
	$(COMPOSE) up -d yugabytedb redis mailpit

setup: ## Create the Python venv and install web dependencies (for tests and dev servers)
	@test -x $(PY) || $(PYTHON) -m venv $(API_VENV)
	$(PY) -m pip install -e "apps/api[dev]"
	$(PY) -m playwright install chromium
	cd apps/web && npm ci

test: test-api test-web ## Run API tests (pytest) and web checks (typecheck + vitest)

test-api: ## pytest (no live network)
	cd apps/api && .venv/bin/python -m pytest -q -m "not network"

test-web: ## TypeScript typecheck + vitest
	cd apps/web && npm run typecheck && npm test

eval: ## Run the evaluation harness (writes a markdown report)
	PYTHONPATH=apps/api $(PY) -m eval.run

lint: ## ruff (API, scripts, eval) + eslint (web)
	cd apps/api && .venv/bin/ruff check --config pyproject.toml . ../../scripts ../../eval
	cd apps/web && npm run lint

dev-api: ## Run the API on the host with auto-reload (needs `make infra`)
	cd apps/api && APP_ENV=dev DATABASE_URL="$(DEV_DATABASE_URL)" REDIS_URL="$(DEV_REDIS_URL)" \
	  SMTP_HOST=localhost N8N_WEBHOOK_BASE= JOBS_MODE=inline \
	  PUBLIC_BASE_URL=http://localhost:5173 WEB_ORIGIN=http://localhost:5173 \
	  .venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8080

dev-web: ## Run the Vite dev server on :5173 (proxies /api to :8080)
	cd apps/web && npm run dev

hf-build: ## Build the single-container Hugging Face Spaces image
	docker build $(DOCKER_BUILD_FLAGS) -f deploy/hf-space/Dockerfile -t $(HF_IMAGE) .

hf-run: ## Run the Hugging Face image locally on http://localhost:7860
	docker run --rm -p 7860:7860 $(HF_IMAGE)
