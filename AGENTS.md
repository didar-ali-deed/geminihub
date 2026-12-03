# Repository Guidelines

## Project Structure & Module Organization

`app/main.py` creates the FastAPI application. API endpoints live in `app/routers/`, request and response models in `app/schemas.py`, database models and setup in `app/models.py` and `app/database.py`, and Gemini/document operations in `app/services/`. The web interface is in `app/templates/index.html`. API tests are in `tests/`. `run.py` is the local development entry point. `storage/` and `uploads/` hold runtime data; do not commit generated databases or uploaded files.

## Build, Test, and Development Commands

- `python -m venv .venv` creates a local virtual environment.
- `.venv\Scripts\Activate.ps1` activates it in PowerShell.
- `python -m pip install -r requirements.txt` installs dependencies.
- `python run.py` starts the reload-enabled server at `http://127.0.0.1:8000`.
- `python -m pytest` runs the API tests.

Set `GEMINI_API_KEY` in `.env` to use Gemini features. `.env.example` documents configuration without secrets.

## Coding Style & Naming Conventions

Follow the existing Python style: four spaces for indentation, `snake_case` for modules, functions, and variables, and `PascalCase` for classes. Keep endpoint code in routers and reusable provider or document logic in services. Use descriptive names and type annotations where they clarify API or service contracts. No formatter or linter is configured in the repository.

## Testing Guidelines

Tests use pytest and FastAPI's `TestClient`; name test files `test_*.py` and test functions `test_*`. Mock external Gemini calls with `unittest.mock.patch` so tests remain independent of API credentials and network availability. Add or update tests for changed routes, persistence, and document handling.

## Commit & Pull Request Guidelines

Recent commits use short, direct summaries, sometimes with a leading verb (for example, `Update gitignore for environment secrets`). Keep commits focused and summaries concise. Pull requests should explain the user-visible or API change, note configuration or data implications, link related issues when available, and include relevant request/response examples or UI screenshots.

## Security & Runtime Data

Never commit `.env`, API keys, uploaded documents, or local database files. Keep secrets in environment variables and preserve the existing ignore rules for `storage/` and `uploads/`.
