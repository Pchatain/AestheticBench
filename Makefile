.PHONY: backend frontend tui figures test lint

# The web labelling app: run `make backend` and `make frontend`, then open http://localhost:5173
backend:
	uv run uvicorn aestheticbench.annotate.api:app --reload --host 127.0.0.1 --port 8000

frontend:
	cd web && npm run dev

# The terminal labelling app
tui:
	uv run aestheticbench annotate

# Every blog figure, into figures/out/
figures:
	uv run python figures/make_all.py

test:
	uv run python -m pytest tests -q

lint:
	uvx ruff check src tests figures
