# API Reference

All tools live in `fs_tools.py`, accept paths **relative to the workspace root**, and **never raise**.
Every failure has the same shape:

```json
{"success": false, "error": "File not found: resumes/ghost.pdf", "error_type": "not_found"}
```

## `read_file(filepath: str) -> dict`

Extracts text and metadata from `.pdf` (pypdf), `.docx` (python-docx, paragraphs and tables in document order), `.txt` and `.md` (UTF-8, UTF-16 with BOM, cp1252, latin-1 fallbacks).

```json
{
  "success": true,
  "filepath": "resumes/resume_alex_chen.txt",
  "content": "ALEX CHEN\nFrontend Engineer\n...",
  "metadata": {
    "filename": "resume_alex_chen.txt",
    "extension": ".txt",
    "size_bytes": 721,
    "modified": "2026-11-29T14:54:01+00:00",
    "char_count": 721,
    "word_count": 106,
    "line_count": 22,
    "encoding": "utf-8-sig"
  }
}
```

Format-specific metadata: PDF adds `page_count` (plus `pdf_title`, `pdf_author` when present); DOCX adds `paragraph_count` and `table_count`. If a file is readable but yields no text (for example a scanned PDF), `success` is still true and `metadata.warnings` explains why.

## `list_files(directory: str, extension: str = None) -> list`

Non-recursive, sorted by name. `extension` accepts `".pdf"`, `"pdf"` or `".PDF"`.

```json
[
  {
    "name": "resume_john_doe.pdf",
    "path": "resumes/resume_john_doe.pdf",
    "extension": ".pdf",
    "size_bytes": 2551,
    "modified": "2026-11-29T14:54:01+00:00"
  }
]
```

An empty list means the folder exists but nothing matched. On failure the list holds a single error object: `[{"success": false, "error": "...", "error_type": "not_found"}]`.

## `write_file(filepath: str, content: str, overwrite: bool = False) -> dict`

Creates parent folders as needed. Only `.txt`, `.md`, `.json`, `.csv`; content up to 1,000,000 characters; refuses to replace an existing file unless `overwrite=True`.

```json
{
  "success": true,
  "filepath": "output/summary_john_doe.md",
  "bytes_written": 713,
  "created_directories": true,
  "overwrote_existing": false
}
```

`overwrite` is an optional addition to the two-argument signature in the assignment brief.

## `search_in_file(filepath: str, keyword: str, context_chars: int = 60) -> dict`

Case-insensitive, literal match (so `C++` works). `context_chars` is clamped to 0-500. `match_count` is the true total; `matches` holds at most 50 entries and `truncated` tells you if more exist. Original casing is preserved in `match`.

```json
{
  "success": true,
  "filepath": "resumes/resume_john_doe.pdf",
  "keyword": "python",
  "match_count": 4,
  "matches": [
    {
      "line": 5,
      "match": "Python",
      "context": "...xperience building scalable REST APIs and data pipelines in Python. Strong focus on testing, observability and clean architect..."
    }
  ],
  "truncated": false
}
```

## Error types

| `error_type` | Meaning |
|---|---|
| `not_found` | File or directory does not exist |
| `not_a_file` / `not_a_directory` | Wrong kind of path |
| `access_denied` | Path resolves outside the workspace |
| `unsupported_type` | Extension not readable (read) or not allowed (write) |
| `corrupted_file` | PDF/DOCX could not be parsed |
| `encrypted_file` | PDF is password protected |
| `file_too_large` / `content_too_large` | Size limit exceeded |
| `already_exists` | `write_file` target exists and `overwrite` is false |
| `invalid_argument` | Empty path, non-string content, empty keyword, null byte |
| `permission_denied` | OS refused access |
| `missing_dependency` | `pypdf` or `python-docx` not installed |
| `unexpected_error` | Anything else (class name and message included) |

Added by the LLM layer (`llm_file_assistant.execute_tool`): `unknown_tool`, `invalid_arguments`, `tool_crashed`.

## LLM-facing schemas

`TOOL_SCHEMAS` in `llm_file_assistant.py` is a provider-neutral list of `{name, description, parameters}` (JSON Schema). A test asserts that every schema's parameters and required fields match the Python function signature, so the two cannot silently drift apart.
