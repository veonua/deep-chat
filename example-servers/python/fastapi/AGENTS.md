# Repository Guidelines

## Project Structure & Module Organization
- src/app/: FastAPI source package (packaging-first src layout).
  - src/app/main.py: API routes, CORS, conversations, and file proxy.
  - src/app/agent_factory.py: Agent construction (model, tools, MCP servers).
- pyproject.toml: Project metadata and packaging config.
- uv.lock: Locked dependency graph.
- Dockerfile: Container build and runtime.

## Build, Test, and Development Commands
- Install deps: `uv sync` — creates `.venv` and installs from `pyproject.toml`/`uv.lock`.
- Install package (editable): `uv pip install -e .`.
- Run dev server: `uv run fastapi run app.main:app --port 8000`.
- Run prod-like server: `uv run fastapi run app.main:app --port 8000 --host 0.0.0.0`.
- Docker build/run:
  - `docker build -t deep-chat-fastapi .`
  - `docker run -p 8000:80 -e OPENAI_API_KEY=YOUR_KEY deep-chat-fastapi`

## Coding Style & Naming Conventions
- Python 3.12, PEP 8, 4-space indentation; prefer type hints.
- Names: modules/functions `snake_case`, classes `PascalCase`, constants `UPPER_SNAKE_CASE`.
- Keep FastAPI routers lean; place agent config in `agent_factory.py` and HTTP concerns in `main.py`.

## Testing Guidelines
- No tests included. If adding tests, use `pytest` and place files under `tests/` named `test_*.py`.
- Example run (after adding pytest to dev deps): `uv run pytest -q`.
- Cover agent selection, request header handling (`X-UserId`, `Authorization`), and the proxy endpoint behavior.

## Commit & Pull Request Guidelines
- Commits: short, imperative subject (50 chars max) + concise body when needed (what/why).
- Reference issues with `Closes #123` when applicable.
- PRs: include purpose, key changes, testing notes, and screenshots/logs for failures.
- Keep diffs focused; update docs/config if behavior changes.

## Security & Configuration Tips
- Required env: `OPENAI_API_KEY`; optional: `OPENAI_MODEL` (default `gpt-4o`).
- Requests must include `X-UserId`; `Authorization` (if present) is forwarded to MCP.
- CORS is wide-open for the example; restrict origins in production.
- The file proxy streams content from OpenAI; validate auth and avoid logging secrets.

## Architecture Overview
- FastAPI app exposes conversation endpoints and a file proxy.
- Agents are built via `get_agent()` with model settings and MCP tools; instances are cached per `(user_id, auth)`.
