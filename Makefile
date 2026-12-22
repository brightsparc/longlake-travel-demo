# Load optional local config (copy .env.example -> .env)
-include .env
export

HOST ?= 127.0.0.1
PORT ?= 8000
APP  := app/main.py
CONSOLE_PORT ?= 3000

.DEFAULT_GOAL := help
comma := ,

.PHONY: help setup install dev browser run test cov lint format typecheck check openapi docs clean \
	up up-all down logs reset admin console mailpit judge-evals disrupt pi pi-forget pi-nuke pi-signout \
	db migrate migration rollback psql

help: ## Show available commands
	@grep -hE '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

setup: install ## Install deps; create .env or add what it lacks, with generated tokens
	@uv run python -m scripts.setup_env

install: ## Install app + dev dependencies
	uv sync

dev: migrate ## Run the backend on :8000 with auto-reload (after `make up`)
	uv run fastapi dev $(APP) --host $(HOST) --port $(PORT)

run: ## Run server in production mode
	uv run fastapi run $(APP) --host $(HOST) --port $(PORT)

test: db ## Run tests
	uv run pytest

cov: db ## Run tests with coverage report
	uv run pytest --cov --cov-report=term-missing

lint: ## Lint and check formatting
	uv run ruff check .
	uv run ruff format --check .

format: ## Auto-fix lint issues and format code
	uv run ruff check --fix .
	uv run ruff format .

typecheck: ## Static type checking
	uv run mypy

check: lint typecheck cov ## Run everything (use before committing)

# Pi's browser: the mock in the backend, or the real Browserbase server from `make browser`.
# Roll back by setting BROWSER_MCP=mock in .env.
browser_mcp_url = $(if $(filter browserbase,$(BROWSER_MCP)),http://localhost:8931/mcp,http://localhost:8000/v1/browserbase/mcp)

browser: ## Run the real Browserbase MCP server on :8931 (set BROWSER_MCP=browserbase in .env, then make pi)
	@test -n "$$BROWSERBASE_API_KEY" -a -n "$$BROWSERBASE_PROJECT_ID" || { echo "Set BROWSERBASE_API_KEY and BROWSERBASE_PROJECT_ID in .env"; exit 1; }
	npx -y @browserbasehq/mcp-server-browserbase@2.4.3 --port 8931 \
		--modelName openai/$(or $(BROWSER_MODEL),$(JUDGE_MODEL)) --modelApiKey "$$OPENAI_API_KEY"

openapi: ## Export OpenAPI/Swagger spec to openapi.json
	uv run python -m scripts.export_openapi openapi.json

docs: ## Open Swagger UI (server must be running)
	open http://$(HOST):$(PORT)/docs

clean: ## Remove caches and build artifacts
	rm -rf .pytest_cache .mypy_cache .ruff_cache .coverage htmlcov
	find . -type d -name __pycache__ -prune -exec rm -rf {} +

up: ## Start Postgres, Mailpit and pgAdmin in Docker; then run `make dev`
	@test -f .env || { echo "No .env: run 'make setup' first"; exit 1; }
	@mkdir -p .data
	@# Left over from `make up-all`, they would hold the ports that `make dev` and others need.
	docker compose rm -sf backend agent console
	docker compose up -d --build --wait

up-all: ## Start everything in Docker, with the backend, agent and console (stop `make dev` first)
	@test -f .env || { echo "No .env: run 'make setup' first"; exit 1; }
	@mkdir -p .data
	docker compose --profile apps up -d --build --wait

down: ## Stop every service (keeps the data)
	docker compose --profile '*' down

logs: ## Follow the services' logs
	docker compose logs -f

reset: down ## Delete the database and all conversations, then start again
	rm -rf .data
	docker volume rm -f longlake_postgres
	$(MAKE) up

db: ## Start only Postgres
	@docker compose up -d --wait postgres

migrate: ## Apply new migrations (dbmate up)
	docker compose run --rm migrate

migration: ## Create a migration: make migration NAME=add_hotels
	@test -n "$(NAME)" || { echo "Usage: make migration NAME=add_hotels"; exit 1; }
	docker compose run --rm --no-deps migrate new $(NAME)

rollback: ## Undo the latest migration (dbmate down)
	docker compose run --rm migrate --no-dump-schema down

psql: db ## Open a SQL prompt on the database
	docker compose exec postgres psql -U travel

admin: ## The admin site (approvals, bookings, flights, users): rebuild and open http://localhost:3000
	docker compose up -d --build --wait console
	@echo "Admin site: http://localhost:$${CONSOLE_PORT:-3000}"

console: ## The admin site as a dev server with hot reload, on http://localhost:3000
	@test -d console/node_modules || pnpm --dir console install
	pnpm --dir console dev

mailpit: ## Run Mailpit without Docker (brew install mailpit)
	@command -v mailpit >/dev/null || { echo "Mailpit is not installed: brew install mailpit"; exit 1; }
	mailpit --listen $(HOST):8025 --smtp $(HOST):1025

disrupt: ## Cancel a flight, or delay it: make disrupt FLIGHT=B6616 DATE=2026-12-28 [MINUTES=90]
	@test -n "$(FLIGHT)" -a -n "$(DATE)" || { echo "usage: make disrupt FLIGHT=B6616 DATE=2026-12-28 [MINUTES=90]"; exit 1; }
	@curl -sS -X POST "http://localhost:8000/v1/flights/$(FLIGHT)/events" \
		-H "authorization: Bearer $$(grep -E '^CONSOLE_API_KEY=' .env | cut -d= -f2-)" \
		-H "x-console-user: dana@acme.example" -H "content-type: application/json" \
		-d '{"date": "$(DATE)", $(if $(MINUTES),"type": "delay"$(comma) "minutes": $(MINUTES),"type": "cancel")}'; echo

pi: ## Chat with the travel agent in Pi's terminal; CONTINUE=1 resumes the last chat, SESSION=<id> a given one, MODEL=gpt-6-luna tries another model (needs `make dev`)
	@curl -fsS -o /dev/null http://localhost:8000/health || { echo "The backend isn't running on :8000: run make dev first"; exit 1; }
	@$(if $(filter browserbase,$(BROWSER_MCP)),nc -z localhost 8931 2>/dev/null || { echo "Nothing is on :8931 for BROWSER_MCP=browserbase: run make browser first"; exit 1; })
	@test -d recipes/travelagent/node_modules || pnpm --dir recipes/travelagent install
	@# Recipes caches each MCP server's tool list; the backend's tools still change, so start fresh.
	@rm -rf recipes/travelagent/.pi/mcp-catalogs
	@# A new chat starts the judge's record of what was said afresh; CONTINUE=1 keeps it.
	@$(if $(CONTINUE)$(SESSION),true,docker compose exec -T postgres psql -U travel -q -c "DELETE FROM utterances WHERE thread_id = 'pi-local'")
	@cd recipes/travelagent && BROWSER_MCP_URL=$(browser_mcp_url) $(if $(MODEL),AGENT_MODEL=$(if $(findstring /,$(MODEL)),,openai/)$(MODEL)) pnpm -s local $(if $(SESSION),--session $(SESSION),$(if $(CONTINUE),--continue,"Get started"))

# Where Pi keeps make pi's chats: its working folder, with / as -.
PI_SESSIONS := $(HOME)/.pi/agent/sessions/--$(subst /,-,$(patsubst /%,%,$(CURDIR)/recipes/travelagent))--

pi-nuke: ## Delete all data (users, trips, bookings, chats, email), then reseed people and flights
	docker compose exec -T postgres psql -U travel -v ON_ERROR_STOP=1 -q < scripts/pi-nuke.sql
	uv run python -m scripts.seed
	rm -f "$(PI_SESSIONS)"/*.jsonl .data/sessions/web/*.jsonl
	curl -fsS -o /dev/null -X DELETE http://localhost:8025/api/v1/messages
	@echo "Everything is cleared. make pi starts onboarding from the email."

pi-forget: ## Sign out of make pi and delete its user and their bookings, to onboard from the start
	docker compose exec -T postgres psql -U travel -v ON_ERROR_STOP=1 -q < scripts/pi-forget.sql

evals: db ## Chat with the real agent and score it: make evals MODELS=gpt-6.3-astra,gpt-6-luna RUNS=3
	@test -d recipes/travelagent/node_modules/vitest || pnpm --dir recipes/travelagent install
	@cd recipes/travelagent && MODELS="$(MODELS)" RUNS="$(RUNS)" pnpm -s evals $(if $(ONLY),-t "$(ONLY)")

judge-evals: ## Ask the judge about labelled bookings: make judge-evals JUDGE_MODEL=gpt-6-luna
	@uv run python -m scripts.judge_evals

pi-signout: ## Sign out of make pi: unlink this Pi's thread and drop its email codes
	docker compose exec -T postgres psql -U travel -c "UPDATE threads SET user_id = NULL WHERE id = 'pi-local'; DELETE FROM email_codes WHERE thread_id = 'pi-local'; DELETE FROM utterances WHERE thread_id = 'pi-local';"
