# Architecture

## Components

```mermaid
flowchart TD
    User["User (CLI / demo.py)"] --> Agent["FileAssistant<br/>agent loop + history"]
    Agent <--> Provider["LLMProvider adapter<br/>Anthropic | OpenAI | Groq | Mock"]
    Provider <--> LLM(("LLM API"))
    Agent --> Exec["execute_tool()<br/>validate arguments"]
    Exec --> Tools["fs_tools.py<br/>read_file | list_files | write_file | search_in_file"]
    Tools --> Guard["_resolve_safe()<br/>sandbox check"]
    Guard --> Disk[("Workspace folder<br/>resumes/  output/")]
```

| Module | Responsibility |
|---|---|
| `fs_tools.py` | The four tools, document parsers, path sandbox. No LLM knowledge at all, so it can be tested and reused alone |
| `llm_file_assistant.py` | Tool schemas, argument validation (`execute_tool`), provider adapters, the agent loop, the CLI |
| `mock_provider.py` | Rule-based stand-in for an LLM so everything runs offline. **Not** a language model |
| `demo.py` | Scripted walkthrough of the tools, the three benchmark requests and a safety check |
| `generate_sample_data.py` | Builds the 8 fictional resumes (PDF via reportlab, DOCX via python-docx, TXT) |

## The agent loop (tool calling sequence)

```mermaid
sequenceDiagram
    participant U as User
    participant A as FileAssistant
    participant L as LLM
    participant T as fs_tools

    U->>A: "Find resumes mentioning Python"
    A->>L: messages + tool schemas
    L-->>A: tool_calls: list_files("resumes")
    A->>T: list_files(...)
    T-->>A: [ {name, size, modified}, ... ]
    A->>L: tool results (JSON)
    L-->>A: tool_calls: search_in_file x 8 (parallel)
    A->>T: search_in_file(...) x 8
    T-->>A: match counts + context
    A->>L: tool results (JSON)
    L-->>A: final text answer
    A-->>U: "6 of 8 resumes mention Python ..."
```

Rules the loop enforces:

1. **The model only requests; our code executes.** The LLM never touches the disk.
2. **Every call is validated** before execution: known tool, required arguments present, no unknown arguments, correct JSON types. A bad call returns an `invalid_arguments` error the model can read and fix.
3. **Errors are data.** Tools never raise. A failure becomes `{"success": false, "error": ..., "error_type": ...}`, so one unreadable file never stops a multi-file task.
4. **Bounded.** `MAX_ITERATIONS = 12` round trips per request; file content in tool results is truncated at 12,000 characters.
5. **History is transactional.** If an API call fails mid-turn, the half-finished turn is removed from history so the next request starts clean (a dangling tool call with no result would otherwise make every later request fail).

## Provider adapters

All adapters implement `add_user_message`, `generate`, `add_tool_results` and `reset`. Only the wire format differs:

| | Anthropic | OpenAI / Groq |
|---|---|---|
| Tool definition | `{name, description, input_schema}` | `{type: "function", function: {name, description, parameters}}` |
| Model requests a tool | `tool_use` content block (arguments already parsed) | `tool_calls[]` (arguments are a JSON *string*, parsed with error handling) |
| Result goes back as | one `user` message with `tool_result` blocks | one `tool` message per call, keyed by `tool_call_id` |
| System prompt | `system=` parameter | first message with role `system` |

Groq exposes an OpenAI-compatible endpoint, so `GroqProvider` is a 3-line subclass: only the base URL, key variable and default model change. No extra Python package is needed.

## Mock engine

`MockProvider` plans each request as a Python generator that `yield`s a batch of tool calls and receives their results, for example `list_files` then `search_in_file` for every file. It drives the same loop, validation and tools as a real model, which makes demos and integration tests deterministic and free. Limits: it only understands the request shapes listed in `mock_provider.py`; free-form questions need a real LLM.

## Security model

| Threat | Control |
|---|---|
| Path traversal / absolute paths | Path is resolved against the workspace root and rejected if it escapes (`access_denied`) |
| Symlink escape | Resolution follows symlinks before the containment check |
| Replacing a resume or writing code | Writes limited to `.txt .md .json .csv`; existing files protected unless `overwrite=true` |
| Resource exhaustion | 10 MB read cap, 1M-character write cap, 50-match search cap, 12-step loop cap |
| Prompt injection inside a resume | Blast radius limited by the above: no shell, no network, no delete tool. Add human confirmation before writes for production use |
| Secrets | API keys come from the environment / `.env` (git-ignored); the container runs as a non-root user |
