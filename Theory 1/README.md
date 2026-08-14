# Assignment 1 — Reliable ReAct Sales Agent

This project demonstrates a sales and customer-service agent with tool calls, a live execution trace, and controlled failure scenarios.

## Requirements

- Python 3.11 or newer
- A modern browser
- Optional: a DeepSeek API key for real LLM mode

## Install

```powershell
cd "Theory 1"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Keep `AGENT_MODE=demo` for a deterministic offline classroom demo. To use DeepSeek, set `AGENT_MODE=llm` and provide `DEEPSEEK_API_KEY` in `.env`. Never commit `.env`.

## Run

```powershell
python -m uvicorn agent-backend.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>.

## Test

```powershell
python -m pytest -q
```

Automated tests do not call a paid model. A live DeepSeek smoke test, when present, is opt-in and skipped without a key.
