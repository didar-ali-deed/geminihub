# GeminiHub

GeminiHub is a local AI workspace built with FastAPI and Google's Gemini API. It combines chat, document analysis, writing tools, coding assistance, and research helpers in one web interface.

## Features

- Chat with Gemini and keep conversation history in a local SQLite database.
- Upload text, PDF, and Word documents for summaries, Q&A, extraction, and comparisons.
- Generate or revise writing, explain or debug code, and draft research material.
- View available Gemini models and choose the model used by the app.

## Requirements

- Python 3.11 or newer
- A Google AI Studio API key. Gemini API access may have free-tier quotas and limits; see Google's [pricing and limits](https://ai.google.dev/gemini-api/docs/pricing).

## Setup

Create and activate a virtual environment, then install the dependencies:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set your key:

```env
GEMINI_API_KEY=your_google_ai_studio_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
DATABASE_URL=sqlite:///./storage/geminihub.db
UPLOAD_DIR=./uploads
```

Keep `.env` private; it contains your API key. The default model is configurable with `GEMINI_MODEL` or through the model selector in the app.

## Run

```powershell
python run.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Interactive API documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Test

```powershell
python -m pytest
```

The tests mock Gemini generation calls, so they do not require a valid API key or consume API quota.

## Project Layout

- `app/routers/` — chat, studio, and document API routes
- `app/services/` — Gemini integration and document text extraction
- `app/templates/` — web interface
- `tests/` — API tests
- `storage/` — local SQLite database at runtime
- `uploads/` — runtime upload directory

The database and uploaded files are local runtime data and are excluded from Git.
