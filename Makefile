.PHONY: install test lint format typecheck run
install:
	uv sync --all-groups
test:
	uv run python tests/run_tests.py
lint:
	uv run ruff check .
format:
	uv run ruff format .
typecheck:
	uv run ty check src
run:
	uv run uvicorn mahadev_fiber.main:app --app-dir src --host 127.0.0.1 --port 8000
