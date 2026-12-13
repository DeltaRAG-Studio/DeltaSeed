.DEFAULT_GOAL := help
SHELL := /bin/bash

.PHONY: help install dev lint test test-front build docker run smoke release-check clean

help: ## Show these targets
	@grep -hE '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

install: ## Install backend + frontend dependencies from lockfiles
	uv sync --frozen --extra dev --extra postgres
	pnpm --dir frontend install --frozen-lockfile

dev: ## API (reload) + Vite dev server
	./scripts/dev.sh

lint: ## Ruff over backend sources and tests
	uv run ruff check src/ tests/

test: ## Backend test suite
	uv run pytest -q tests/

test-front: ## Frontend typecheck, unit tests and production build
	pnpm --dir frontend typecheck
	pnpm --dir frontend test
	pnpm --dir frontend build

build: ## Build the runtime container image
	docker compose build app

run: ## Run the stack and follow app logs
	docker compose up -d --build
	docker compose logs -f app

smoke: ## Everything CI checks, locally
	./scripts/smoke.sh

release-check: ## Verify the working tree is ready for a tag
	uv run ruff check src/ tests/
	uv run pytest -q tests/
	@test -f CHANGELOG.md || (echo "CHANGELOG.md is missing" && exit 1)
	@grep -q "^## \[Unreleased\]" CHANGELOG.md || (echo "CHANGELOG.md has no [Unreleased] section" && exit 1)

clean: ## Remove local build and test caches
	rm -rf .pytest_cache .ruff_cache dist build
	find . -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
