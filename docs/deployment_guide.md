# Deployment Guide

## 1. Local (recommended for development and the demo)

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # optional: add ONE API key
python demo.py                                         # guided demo
python llm_file_assistant.py --interactive             # chat
pytest                                                 # 88 offline tests
```

No key? Everything still runs on the offline mock engine (a startup notice says so).

## 2. Docker

```bash
docker build -t resume-file-assistant .
docker run --rm resume-file-assistant --provider mock "Find resumes mentioning Python experience"

# with a real model, and your own resumes mounted read-only
docker run --rm -it -e ANTHROPIC_API_KEY \
  -v "$PWD/resumes:/app/resumes:ro" -v "$PWD/output:/app/output" \
  resume-file-assistant --interactive
```

Docker Compose:

```bash
docker compose run --rm assistant                       # interactive
docker compose run --rm assistant "List the PDF files"  # one-shot
docker compose --profile demo run --rm demo             # scripted demo
```

The image uses a multi-stage build, runs as non-root user `appuser` (uid 1000), and bakes in the sample resumes. On Linux, make sure `./output` is writable by uid 1000.

## 3. Continuous integration

`.github/workflows/ci.yml` runs on every push to `main` and on pull requests:

1. **test job**: Python 3.10 / 3.11 / 3.12 matrix, flake8 (hard-fail on syntax errors and undefined names, style via `.flake8`), then `pytest`.
2. **docker job**: builds the image and smoke-tests it with the mock engine (no secrets needed in CI).

The default pipeline needs no secrets. A live-model job would require API keys stored as GitHub Actions secrets.

## 4. Environment variables

| Variable | Purpose | Default |
|---|---|---|
| `ANTHROPIC_API_KEY` | Use Anthropic | - |
| `OPENAI_API_KEY` | Use OpenAI | - |
| `GROQ_API_KEY` | Use Groq | - |
| `ANTHROPIC_MODEL` / `OPENAI_MODEL` / `GROQ_MODEL` | Model override | `claude-sonnet-5-5` / `gpt-4o-mini` / `llama-3.3-70b-versatile` |
| `FS_TOOLS_BASE_DIR` | Sandbox root for `fs_tools` | current directory |

Provider selection order when `--provider` is not given: Anthropic, OpenAI, Groq, then the mock engine.

## 5. Troubleshooting

| Symptom | Fix |
|---|---|
| `[notice] No API key found - using the offline MOCK engine` | Expected without a key. Add one to `.env` for a real LLM |
| `ANTHROPIC_API_KEY is not set` | You passed `--provider anthropic` without a key |
| Model-not-found error from the API | Set the matching `*_MODEL` variable to a model your account can use |
| `Access denied: path is outside the allowed workspace` | Working as designed; use paths relative to the project |
| "No text could be extracted" for a PDF | The PDF is scanned images and needs OCR |
| Compose: cannot write to `output/` | `chown`/`chmod` the folder for uid 1000 |
