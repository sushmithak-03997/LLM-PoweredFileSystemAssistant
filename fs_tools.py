"""
fs_tools.py - Four file system tools for an LLM-powered resume assistant (Part A).

Tools
-----
    read_file(filepath)                              -> dict   text + metadata (PDF, DOCX, TXT, MD)
    list_files(directory, extension=None)            -> list   file metadata (name, size, modified)
    write_file(filepath, content, overwrite=False)   -> dict   create / save a text file
    search_in_file(filepath, keyword, context_chars) -> dict   case-insensitive search with context

Design rules
------------
* This module knows nothing about LLMs, so it can be tested and reused on its own.
* Tools NEVER raise. Every failure is returned as
  ``{"success": False, "error": "<message>", "error_type": "<code>"}`` so an LLM (or any
  caller) can read the problem and recover.
* All paths are relative to a sandbox ("workspace") root. Anything that resolves outside it
  (``../``, absolute paths, symlinks pointing out) is rejected with ``access_denied``.
* Writes are limited to a few text formats and never replace a file unless ``overwrite=True``.

The workspace root defaults to the ``FS_TOOLS_BASE_DIR`` environment variable, or the current
directory. Change it in code with ``set_base_dir()``.
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

# ----------------------------------------------------------------------------- configuration

MAX_READ_BYTES = 10 * 1024 * 1024        # refuse to parse files larger than 10 MB
MAX_WRITE_CHARS = 1_000_000              # refuse to write more than 1M characters
MAX_SEARCH_MATCHES = 50                  # matches returned per search (true total still reported)
MAX_CONTEXT_CHARS = 500                  # upper bound for the search context window

READABLE_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}
WRITABLE_EXTENSIONS = {".txt", ".md", ".json", ".csv"}

_BASE_DIR: Path = Path(os.environ.get("FS_TOOLS_BASE_DIR", os.getcwd())).resolve()


def set_base_dir(path: "str | os.PathLike[str]") -> None:
    """Set the sandbox root that every tool path is resolved against."""
    global _BASE_DIR
    _BASE_DIR = Path(path).resolve()


def get_base_dir() -> Path:
    """Return the current sandbox root."""
    return _BASE_DIR


# ----------------------------------------------------------------------------- helpers

def _error(message: str, error_type: str, **extra: Any) -> dict:
    """Uniform failure shape used by every tool."""
    return {"success": False, "error": message, "error_type": error_type, **extra}


def _iso(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat(timespec="seconds")


def _resolve_safe(path: Any) -> "tuple[Optional[Path], Optional[dict]]":
    """
    Turn a user/LLM supplied path into an absolute path inside the sandbox.

    Returns ``(resolved_path, None)`` on success or ``(None, error_dict)`` on failure.
    ``Path.resolve()`` collapses ``..`` and follows symlinks BEFORE the containment check, so
    traversal and symlink escapes are both caught.
    """
    if not isinstance(path, str) or not path.strip():
        return None, _error("Path must be a non-empty string.", "invalid_argument")
    if "\x00" in path:
        return None, _error("Path contains a null byte.", "invalid_argument")
    try:
        base = _BASE_DIR
        resolved = (base / path.strip()).resolve()  # an absolute path replaces `base` here
        resolved.relative_to(base)
    except ValueError:
        return None, _error("Access denied: path is outside the allowed workspace.", "access_denied")
    except (OSError, RuntimeError) as exc:  # e.g. symlink loop
        return None, _error(f"Invalid path: {exc}", "invalid_argument")
    return resolved, None


def _rel(path: Path) -> str:
    """Path relative to the sandbox root, always with forward slashes."""
    try:
        return path.relative_to(_BASE_DIR).as_posix()
    except ValueError:
        return path.as_posix()


def _decode_text(raw: bytes) -> "tuple[str, str]":
    """Decode bytes trying UTF-16 (with BOM), UTF-8, cp1252 then latin-1 (never fails)."""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16"), "utf-16"
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1"), "latin-1"


# ----------------------------------------------------------------------------- document parsers
# Each parser returns (text, extra_metadata) or raises _ParseError(error_dict).

class _ParseError(Exception):
    def __init__(self, error: dict):
        super().__init__(error.get("error", ""))
        self.error = error


def _parse_text(path: Path) -> "tuple[str, dict]":
    text, encoding = _decode_text(path.read_bytes())
    return text, {"encoding": encoding}


def _parse_pdf(path: Path) -> "tuple[str, dict]":
    try:
        from pypdf import PdfReader
    except ImportError:
        raise _ParseError(_error("pypdf is not installed. Run: pip install pypdf", "missing_dependency"))
    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            try:
                ok = reader.decrypt("")
            except Exception:
                ok = 0
            if not ok:
                raise _ParseError(_error("PDF is password protected.", "encrypted_file"))
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
        info = reader.metadata
    except _ParseError:
        raise
    except Exception as exc:
        raise _ParseError(_error(f"Could not parse PDF: {type(exc).__name__}: {exc}", "corrupted_file"))
    extra: dict = {"page_count": len(pages)}
    if info is not None:
        if getattr(info, "title", None):
            extra["pdf_title"] = str(info.title)
        if getattr(info, "author", None):
            extra["pdf_author"] = str(info.author)
    return "\n".join(p for p in pages if p), extra


def _parse_docx(path: Path) -> "tuple[str, dict]":
    try:
        from docx import Document
        from docx.table import Table
        from docx.text.paragraph import Paragraph
    except ImportError:
        raise _ParseError(_error("python-docx is not installed. Run: pip install python-docx", "missing_dependency"))
    try:
        document = Document(str(path))
        lines: list = []
        paragraph_count = 0
        table_count = 0
        # Walk the body in document order so tables stay between the paragraphs around them.
        for child in document.element.body.iterchildren():
            tag = child.tag.rsplit("}", 1)[-1]
            if tag == "p":
                paragraph_count += 1
                text = Paragraph(child, document).text.strip()
                if text:
                    lines.append(text)
            elif tag == "tbl":
                table_count += 1
                for row in Table(child, document).rows:
                    cells: list = []
                    for cell in row.cells:
                        value = cell.text.strip()
                        if value and value not in cells:  # merged cells repeat their text
                            cells.append(value)
                    if cells:
                        lines.append(" | ".join(cells))
    except Exception as exc:
        raise _ParseError(_error(f"Could not parse DOCX: {type(exc).__name__}: {exc}", "corrupted_file"))
    return "\n".join(lines), {"paragraph_count": paragraph_count, "table_count": table_count}


_PARSERS = {".txt": _parse_text, ".md": _parse_text, ".pdf": _parse_pdf, ".docx": _parse_docx}


# ----------------------------------------------------------------------------- tool 1: read_file

def read_file(filepath: str) -> dict:
    """
    Read a resume (PDF, DOCX, TXT or MD) and return its text plus metadata.

    Returns on success::

        {"success": True, "filepath": "resumes/a.pdf", "content": "...",
         "metadata": {"filename", "extension", "size_bytes", "modified", "char_count",
                      "word_count", "line_count", ...format specific keys...}}

    If the file is readable but contains no text (e.g. a scanned PDF) ``success`` is still True
    and ``metadata["warnings"]`` explains why. Failures return ``{"success": False, ...}``.
    """
    try:
        path, err = _resolve_safe(filepath)
        if err:
            return err
        if not path.exists():
            return _error(f"File not found: {filepath}", "not_found")
        if not path.is_file():
            return _error(f"Not a file: {filepath}", "not_a_file")
        ext = path.suffix.lower()
        if ext not in _PARSERS:
            supported = ", ".join(sorted(READABLE_EXTENSIONS))
            return _error(f"Unsupported file type '{ext or '(none)'}'. Supported: {supported}", "unsupported_type")
        stat = path.stat()
        if stat.st_size > MAX_READ_BYTES:
            return _error(f"File is too large ({stat.st_size} bytes; limit {MAX_READ_BYTES}).", "file_too_large")

        try:
            text, extra = _PARSERS[ext](path)
        except _ParseError as exc:
            return exc.error

        text = text.replace("\r\n", "\n").replace("\r", "\n")
        metadata = {
            "filename": path.name,
            "extension": ext,
            "size_bytes": stat.st_size,
            "modified": _iso(stat.st_mtime),
            "char_count": len(text),
            "word_count": len(text.split()),
            "line_count": len(text.splitlines()),
            **extra,
        }
        if not text.strip():
            metadata["warnings"] = [
                "No text could be extracted. The file may be empty or a scanned image that needs OCR."
            ]
        return {"success": True, "filepath": _rel(path), "content": text, "metadata": metadata}
    except PermissionError:
        return _error(f"Permission denied: {filepath}", "permission_denied")
    except Exception as exc:  # last line of defence: tools never raise
        return _error(f"{type(exc).__name__}: {exc}", "unexpected_error")


# ----------------------------------------------------------------------------- tool 2: list_files

def list_files(directory: str, extension: Optional[str] = None) -> list:
    """
    List the files directly inside ``directory`` (non-recursive, sorted by name).

    ``extension`` filters by type and is forgiving: ``".pdf"``, ``"pdf"`` and ``".PDF"`` all work.
    Each item: ``{"name", "path", "extension", "size_bytes", "modified"}``.
    An empty list means the folder exists but nothing matched. On failure the list holds a
    single error dict: ``[{"success": False, "error": ..., "error_type": ...}]``.
    """
    try:
        folder, err = _resolve_safe(directory)
        if err:
            return [err]
        if not folder.exists():
            return [_error(f"Directory not found: {directory}", "not_found")]
        if not folder.is_dir():
            return [_error(f"Not a directory: {directory}", "not_a_directory")]

        wanted = None
        if extension is not None:
            if not isinstance(extension, str):
                return [_error("extension must be a string such as '.pdf'.", "invalid_argument")]
            wanted = extension.strip().lower()
            if wanted:
                wanted = wanted if wanted.startswith(".") else "." + wanted
            else:
                wanted = None

        folder_rel = _rel(folder)
        results = []
        for entry in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
            if not entry.is_file():
                continue
            ext = entry.suffix.lower()
            if wanted and ext != wanted:
                continue
            stat = entry.stat()
            results.append({
                "name": entry.name,
                "path": entry.name if folder_rel == "." else f"{folder_rel}/{entry.name}",
                "extension": ext,
                "size_bytes": stat.st_size,
                "modified": _iso(stat.st_mtime),
            })
        return results
    except PermissionError:
        return [_error(f"Permission denied: {directory}", "permission_denied")]
    except Exception as exc:
        return [_error(f"{type(exc).__name__}: {exc}", "unexpected_error")]


# ----------------------------------------------------------------------------- tool 3: write_file

def write_file(filepath: str, content: str, overwrite: bool = False) -> dict:
    """
    Write ``content`` to a file, creating parent directories if needed.

    Only ``.txt .md .json .csv`` may be written (so a resume can never be replaced and no code can
    be planted). An existing file is NOT replaced unless ``overwrite=True``.

    Success: ``{"success": True, "filepath", "bytes_written", "created_directories",
    "overwrote_existing"}``. Failure: ``{"success": False, "error", "error_type"}``.
    """
    try:
        path, err = _resolve_safe(filepath)
        if err:
            return err
        if not isinstance(content, str):
            return _error("content must be a string.", "invalid_argument")
        ext = path.suffix.lower()
        if ext not in WRITABLE_EXTENSIONS:
            allowed = ", ".join(sorted(WRITABLE_EXTENSIONS))
            return _error(f"Cannot write '{ext or '(no extension)'}' files. Allowed: {allowed}", "unsupported_type")
        if len(content) > MAX_WRITE_CHARS:
            return _error(f"Content is too large ({len(content)} chars; limit {MAX_WRITE_CHARS}).", "content_too_large")
        if path.exists() and path.is_dir():
            return _error(f"Not a file: {filepath}", "not_a_file")
        existed = path.exists()
        if existed and not overwrite:
            return _error(
                f"File already exists: {_rel(path)}. Pass overwrite=true to replace it, or choose another name.",
                "already_exists",
            )
        created_dirs = not path.parent.exists()
        path.parent.mkdir(parents=True, exist_ok=True)
        data = content.encode("utf-8")
        with open(path, "wb") as handle:
            handle.write(data)
        return {
            "success": True,
            "filepath": _rel(path),
            "bytes_written": len(data),
            "created_directories": created_dirs,
            "overwrote_existing": existed,
        }
    except PermissionError:
        return _error(f"Permission denied: {filepath}", "permission_denied")
    except Exception as exc:
        return _error(f"{type(exc).__name__}: {exc}", "unexpected_error")


# ----------------------------------------------------------------------------- tool 4: search_in_file

def search_in_file(filepath: str, keyword: str, context_chars: int = 60) -> dict:
    """
    Case-insensitive, literal search for ``keyword`` inside a document (PDF, DOCX, TXT, MD).

    The keyword is matched literally (so ``C++`` works) and spaces match any whitespace, so a
    phrase wrapped across two lines in a PDF is still found. ``context_chars`` (clamped to
    0-500) is how much surrounding text to include on each side of a match.

    Success::

        {"success": True, "filepath", "keyword", "match_count": <true total>,
         "matches": [{"line": 5, "match": "Python", "context": "...text around it..."}],
         "truncated": False}

    ``matches`` holds at most ``MAX_SEARCH_MATCHES`` entries; ``truncated`` says if more exist.
    """
    try:
        path, err = _resolve_safe(filepath)
        if err:
            return err
        if not isinstance(keyword, str) or not keyword.strip():
            return _error("keyword must be a non-empty string.", "invalid_argument")
        try:
            context = max(0, min(int(context_chars), MAX_CONTEXT_CHARS))
        except (TypeError, ValueError):
            return _error("context_chars must be an integer.", "invalid_argument")

        doc = read_file(filepath)
        if not doc.get("success"):
            return doc
        text = doc["content"]

        term = keyword.strip()
        pattern = re.compile(re.escape(term).replace("\\ ", r"\s+"), re.IGNORECASE)

        matches = []
        total = 0
        for m in pattern.finditer(text):
            total += 1
            if len(matches) >= MAX_SEARCH_MATCHES:
                continue  # keep counting, stop collecting
            start, end = m.span()
            left = max(0, start - context)
            right = min(len(text), end + context)
            snippet = re.sub(r"\s+", " ", text[left:right]).strip()
            matches.append({
                "line": text.count("\n", 0, start) + 1,
                "match": re.sub(r"\s+", " ", m.group(0)),
                "context": ("..." if left > 0 else "") + snippet + ("..." if right < len(text) else ""),
            })
        return {
            "success": True,
            "filepath": doc["filepath"],
            "keyword": term,
            "match_count": total,
            "matches": matches,
            "truncated": total > len(matches),
        }
    except Exception as exc:
        return _error(f"{type(exc).__name__}: {exc}", "unexpected_error")


__all__ = ["read_file", "list_files", "write_file", "search_in_file", "set_base_dir", "get_base_dir"]
