# TCM Triage Agent

Minimal FastAPI MVP for an educational clinical triage assistant powered by the DeepSeek API.

## Setup

1. Create a virtual environment and install dependencies:

   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env` and add your DeepSeek API key:

   ```bash
   copy .env.example .env
   ```

   Set `DEEPSEEK_API_KEY` in `.env`. Never commit your real API key.

## Run

```bash
uvicorn main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser.

## API

**POST** `/analyze`

Request body:

```json
{
  "case_text": "A student feels dizzy after long lab work."
}
```

Returns parsed JSON from the AI model.

## Project layout

- `main.py` — FastAPI application
- `index.html` — frontend UI
- `requirements.txt` — Python dependencies
- `prompts/case_prompt.txt` — system prompt for the AI
- `.gitignore` — excludes local secrets and cache files
- `.env.example` — template for environment variables
- `README.md` — setup and run instructions
- `.env` — local secrets (create from `.env.example`; not committed)
