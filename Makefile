.PHONY: help setup dev dashboard test test-unit test-integration lint format types clean

help:
	@echo "LoopGuard make targets:"
	@echo "  setup             Install deps + pre-commit hooks"
	@echo "  dev               Run FastAPI backend on :8000 (uvicorn --reload)"
	@echo "  dashboard         Run Streamlit dashboard on :8501 (Phase 7+)"
	@echo "  test              Run all pytest tiers"
	@echo "  test-unit         Run only unit-marked tests"
	@echo "  test-integration  Run only integration-marked tests"
	@echo "  lint              ruff check + mypy"
	@echo "  format            ruff format + ruff check --fix"
	@echo "  types             Generate TypeScript types from Pydantic models (Next.js path only)"
	@echo "  clean             Remove caches and build artifacts"

setup:
	uv sync --extra dev
	uv run pre-commit install

dev:
	uv run uvicorn backend.app:app --reload --host 0.0.0.0 --port 8000

dashboard:
	uv run streamlit run backend/ui/dashboard.py

test:
	uv run pytest

test-unit:
	uv run pytest -m unit

test-integration:
	uv run pytest -m integration

lint:
	uv run ruff check .
	uv run mypy backend

format:
	uv run ruff format .
	uv run ruff check --fix .

types:
	uv run python scripts/generate_typescript_types.py

clean:
	rm -rf .venv .mypy_cache .pytest_cache .ruff_cache
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name "*.egg-info" -exec rm -rf {} +
