# Resume File Assistant: LLM Function Calling with File System Tools

An LLM assistant that manages resume files by **calling Python tools**. The model decides which tool to use; our code validates and runs it inside a sandbox, then feeds the result back to the model.

```
User ──► FileAssistant (agent loop) ◄──► LLM (Anthropic / OpenAI / Groq / Mock)
              │
              ▼
        execute_tool()  ──►  fs_tools.py  ──►  resumes/  output/
        (validates args)     (4 tools + sandbox)
```

## What is included

| Requirement | Where |
|---|---|
| `read_file`, `list_files`, `write_file`, `search_in_file` | [`fs_tools.py`](fs_tools.py) |
| LLM integration with tool calling | [`llm_file_assistant.py`](llm_file_assistant.py) |
| 8 dummy resumes (3 PDF, 2 DOCX, 3 TXT) | [`resumes/`](resumes) (regenerate with `generate_sample_data.py`) |
| `requirements.txt` | [`requirements.txt`](requirements.txt) |
| Tests (88, fully offline) | [`tests/`](tests) |
| Offline fallback engine (no API key needed) | [`mock_provider.py`](mock_provider.py) |
| Scripted demo for the video | [`demo.py`](demo.py), script in [`docs/DEMO_VIDEO_GUIDE.md`](docs/DEMO_VIDEO_GUIDE.md) |
| Docker + CI | `Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml` |

## Setup

Requires Python 3.10+.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # then add ONE API key (optional)
```

No key? Everything still runs on the offline mock engine (a notice is printed). **Use a real model for the demo video.**

| Provider | Variable | Default model |
|---|---|---|
| Anthropic | `ANTHROPIC_API_KEY` | `claude-sonnet-5-5` |
| OpenAI | `OPENAI_API_KEY` | `gpt-4o-mini` |
| Groq (free tier) | `GROQ_API_KEY` | `llama-3.3-70b-versatile` |

Override a model with `ANTHROPIC_MODEL`, `OPENAI_MODEL` or `GROQ_MODEL`. Provider choice when `--provider` is omitted: Anthropic, then OpenAI, then Groq, then mock.

## Usage

```bash
# one-shot requests
python llm_file_assistant.py "Read all resumes in the resumes folder"
python llm_file_assistant.py "Find resumes mentioning Python experience"
python llm_file_assistant.py "Create a summary file for resume_john_doe.pdf"

# chat mode (type 'reset' to clear history, 'exit' to quit)
python llm_file_assistant.py --interactive

# choose a provider, hide the tool trace
python llm_file_assistant.py --provider openai --quiet "List the PDF files"

# guided demo
python demo.py
```

The tool trace shows what the model did:

```
  [step 1] tool call: list_files(directory='resumes')
            -> 8 file(s)
  [step 2] tool call: search_in_file(filepath='resumes/resume_john_doe.pdf', keyword='Python')
            -> 4 match(es) in resumes/resume_john_doe.pdf
```

### Using the tools without an LLM

```python
import fs_tools

fs_tools.list_files("resumes", ".pdf")
fs_tools.read_file("resumes/resume_john_doe.pdf")["metadata"]
fs_tools.search_in_file("resumes/resume_john_doe.pdf", "python")["match_count"]
fs_tools.write_file("output/notes.md", "# Notes")
```

## The tools

| Tool | Signature | Notes |
|---|---|---|
| `read_file` | `(filepath) -> dict` | PDF (pypdf), DOCX (python-docx, tables included), TXT/MD with encoding fallbacks. Returns `content` + `metadata` |
| `list_files` | `(directory, extension=None) -> list` | Name, path, size, modified. Extension filter accepts `.pdf`, `pdf`, `PDF` |
| `write_file` | `(filepath, content, overwrite=False) -> dict` | Creates folders. Only `.txt .md .json .csv`. Refuses to overwrite by default |
| `search_in_file` | `(filepath, keyword, context_chars=60) -> dict` | Case-insensitive literal search (`C++` works) with surrounding context |

Every failure has the same shape and tools never raise:
`{"success": false, "error": "File not found: ...", "error_type": "not_found"}`. Full reference: [`docs/api_reference.md`](docs/api_reference.md).

## Safety

- **Path sandbox:** every path is resolved (`..` collapsed, symlinks followed) and rejected with `access_denied` if it leaves the workspace.
- **Write limits:** only text formats, no overwriting without `overwrite=true`, so a resume can never be replaced.
- **Validated tool calls:** unknown tools, missing/extra arguments and wrong types return an error the model can correct.
- **Bounded loop:** 12 model round trips per request; file text sent to the model is capped at 12,000 characters.
- No shell, network or delete tools exist, which limits the damage from prompt injection hidden in a resume. See [`docs/architecture.md`](docs/architecture.md).

## Tests

```bash
pytest -v          # 88 tests, no network or API key needed
flake8 .
```

## Docker

```bash
docker build -t resume-file-assistant .
docker run --rm resume-file-assistant --provider mock "List the PDF files"

# real model, your own resumes mounted
docker run --rm -it -e ANTHROPIC_API_KEY \
  -v "$PWD/resumes:/app/resumes:ro" -v "$PWD/output:/app/output" \
  resume-file-assistant --interactive

# docker compose (reads keys from .env)
docker compose run --rm assistant "Find resumes mentioning Python experience"
docker compose --profile demo run --rm demo
```

## Limitations

- Scanned (image-only) PDFs return a warning because there is no OCR.
- The mock engine understands only a handful of request shapes; it is not a language model.
- Very large resumes are truncated before being sent to the model.

## Project structure

```
fs_tools.py            the four tools + sandbox (no LLM knowledge)
llm_file_assistant.py  tool schemas, validation, provider adapters, agent loop, CLI
mock_provider.py       offline rule-based engine
demo.py                scripted walkthrough for the video
generate_sample_data.py  builds the 8 fictional resumes
resumes/  output/  tests/  docs/
```
