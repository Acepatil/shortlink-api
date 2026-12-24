.PHONY: help install lint format test quality run up down lock

help: ## Show this list
	@grep -E '^[a-z]+:.*##' $(MAKEFILE_LIST) | sed -E 's/:.*## /\t/'

install: ## Install dependencies and the pre-commit hook
	pip install -r requirements.txt -r requirements-dev.txt
	pre-commit install

lint: ## Check style and formatting
	ruff check .
	ruff format --check .

format: ## Fix style and formatting
	ruff check --fix .
	ruff format .

test: ## Run all tests with coverage
	pytest

quality: ## Run the SQL data-quality checks on DATABASE_URL
	python -m app.quality

run: ## Run the API locally with auto-reload (needs .env)
	alembic upgrade head
	uvicorn app.main:app --reload

up: ## Start the API and Postgres in Docker
	docker compose up --build

down: ## Stop the Docker stack, keeping its data
	docker compose down

lock: ## Regenerate the locked requirements files
	uv pip compile --universal --python-version 3.13 --generate-hashes requirements.in -o requirements.txt
	uv pip compile --universal --python-version 3.13 --generate-hashes requirements-dev.in -o requirements-dev.txt
