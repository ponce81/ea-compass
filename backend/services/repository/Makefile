.DEFAULT_GOAL := help
.PHONY: help install dev test lint format check

help:     ## Show this list
	@grep -E '^[a-z]+:.*##' $(MAKEFILE_LIST) | awk -F ':.*## *' '{printf "  make %-9s %s\n", $$1, $$2}'

install:  ## Install dependencies from uv.lock
	uv sync --locked

dev:      ## Run the service with auto-reload
	uv run fastapi dev app/main.py

test:     ## Run the tests
	uv run pytest

lint:     ## Check style and formatting (changes nothing)
	uv run ruff check .
	uv run ruff format --check .

format:   ## Fix style and formatting
	uv run ruff check --fix .
	uv run ruff format .

check: lint test  ## Everything CI will check
