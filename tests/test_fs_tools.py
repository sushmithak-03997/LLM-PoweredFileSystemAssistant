"""Tests for fs_tools.py. Run with:  pytest -v"""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import fs_tools  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def workspace(tmp_path):
    """An isolated sandbox with a few files of each supported type."""
    fs_tools.set_base_dir(tmp_path)
    (tmp_path / "resumes").mkdir()
    (tmp_path / "resumes" / "a.txt").write_text(
        "Jane Roe\nBuilt APIs in Python and Go.\nAlso used python for scripting.\nC++ on the side.\n",
        encoding="utf-8",
    )
    (tmp_path / "resumes" / "b.txt").write_text("No relevant skills here.", encoding="utf-8")
    (tmp_path / "resumes" / "empty.txt").write_text("", encoding="utf-8")
    (tmp_path / "resumes" / "notes.md").write_text("# Notes", encoding="utf-8")
    (tmp_path / "resumes" / "image.png").write_bytes(b"\x89PNG\r\n")
    yield tmp_path
    fs_tools.set_base_dir(PROJECT_ROOT)


# ---------------------------------------------------------------- read_file

def test_read_txt(workspace):
    r = fs_tools.read_file("resumes/a.txt")
    assert r["success"] is True
    assert "Python" in r["content"]
    assert r["filepath"] == "resumes/a.txt"
    meta = r["metadata"]
    assert meta["extension"] == ".txt" and meta["word_count"] > 5 and meta["size_bytes"] > 0
    assert "modified" in meta


def test_read_empty_file_warns(workspace):
    r = fs_tools.read_file("resumes/empty.txt")
    assert r["success"] is True and r["content"] == ""
    assert r["metadata"]["warnings"]


def test_read_missing_file(workspace):
    r = fs_tools.read_file("resumes/nope.txt")
    assert r["success"] is False and r["error_type"] == "not_found"


def test_read_unsupported_type(workspace):
    r = fs_tools.read_file("resumes/image.png")
    assert r["success"] is False and r["error_type"] == "unsupported_type"


def test_read_directory_is_rejected(workspace):
    r = fs_tools.read_file("resumes")
    assert r["success"] is False and r["error_type"] == "not_a_file"


def test_read_corrupt_pdf_and_docx(workspace):
    (workspace / "resumes" / "bad.pdf").write_bytes(b"this is not a pdf")
    (workspace / "resumes" / "bad.docx").write_bytes(b"this is not a docx")
    assert fs_tools.read_file("resumes/bad.pdf")["error_type"] == "corrupted_file"
    assert fs_tools.read_file("resumes/bad.docx")["error_type"] == "corrupted_file"


def test_read_non_utf8_text(workspace):
    (workspace / "resumes" / "latin.txt").write_bytes("Café résumé".encode("cp1252"))
    r = fs_tools.read_file("resumes/latin.txt")
    assert r["success"] and "Café" in r["content"]


def test_read_too_large(workspace, monkeypatch):
    monkeypatch.setattr(fs_tools, "MAX_READ_BYTES", 10)
    r = fs_tools.read_file("resumes/a.txt")
    assert r["success"] is False and r["error_type"] == "file_too_large"


def test_read_real_sample_resumes():
    """The generated sample data (PDF, DOCX and TXT) must all parse."""
    fs_tools.set_base_dir(PROJECT_ROOT)
    files = fs_tools.list_files("resumes")
    assert 5 <= len(files) <= 10
    assert {f["extension"] for f in files} == {".pdf", ".docx", ".txt"}
    for f in files:
        r = fs_tools.read_file(f["path"])
        assert r["success"], r
        assert r["metadata"]["word_count"] > 50


# --------------------------------------------------------------- list_files

def test_list_all_files_with_metadata(workspace):
    files = fs_tools.list_files("resumes")
    assert [f["name"] for f in files] == ["a.txt", "b.txt", "empty.txt", "image.png", "notes.md"]
    first = files[0]
    assert set(first) == {"name", "path", "extension", "size_bytes", "modified"}


@pytest.mark.parametrize("ext", [".txt", "txt", ".TXT"])
def test_list_extension_filter_is_forgiving(workspace, ext):
    assert [f["name"] for f in fs_tools.list_files("resumes", ext)] == ["a.txt", "b.txt", "empty.txt"]


def test_list_no_matches_returns_empty_list(workspace):
    assert fs_tools.list_files("resumes", ".pdf") == []


def test_list_skips_subdirectories(workspace):
    (workspace / "resumes" / "sub").mkdir()
    assert "sub" not in [f["name"] for f in fs_tools.list_files("resumes")]


def test_list_missing_directory(workspace):
    result = fs_tools.list_files("missing")
    assert result[0]["success"] is False and result[0]["error_type"] == "not_found"


def test_list_on_a_file_path(workspace):
    result = fs_tools.list_files("resumes/a.txt")
    assert result[0]["error_type"] == "not_a_directory"


# --------------------------------------------------------------- write_file

def test_write_creates_directories(workspace):
    r = fs_tools.write_file("output/deep/nested/summary.md", "# Hello")
    assert r["success"] and r["created_directories"] is True
    assert (workspace / "output/deep/nested/summary.md").read_text() == "# Hello"
    assert r["bytes_written"] == len("# Hello")


def test_write_unicode(workspace):
    assert fs_tools.write_file("output/u.txt", "naïve – ✓")["success"]
    assert (workspace / "output/u.txt").read_text(encoding="utf-8") == "naïve – ✓"


def test_write_refuses_overwrite_by_default(workspace):
    assert fs_tools.write_file("output/x.txt", "one")["success"]
    r = fs_tools.write_file("output/x.txt", "two")
    assert r["success"] is False and r["error_type"] == "already_exists"
    assert (workspace / "output/x.txt").read_text() == "one"
    r = fs_tools.write_file("output/x.txt", "two", overwrite=True)
    assert r["success"] and r["overwrote_existing"] is True
    assert (workspace / "output/x.txt").read_text() == "two"


@pytest.mark.parametrize("name", ["output/evil.py", "output/evil.exe", "output/noext", "resumes/a.pdf"])
def test_write_blocks_disallowed_extensions(workspace, name):
    r = fs_tools.write_file(name, "x")
    assert r["success"] is False and r["error_type"] == "unsupported_type"


def test_write_content_limits(workspace, monkeypatch):
    monkeypatch.setattr(fs_tools, "MAX_WRITE_CHARS", 5)
    assert fs_tools.write_file("output/big.txt", "123456")["error_type"] == "content_too_large"
    assert fs_tools.write_file("output/ok.txt", 123)["error_type"] == "invalid_argument"


# ----------------------------------------------------------- search_in_file

def test_search_is_case_insensitive_with_context(workspace):
    r = fs_tools.search_in_file("resumes/a.txt", "PYTHON")
    assert r["success"] and r["match_count"] == 2
    assert {m["match"] for m in r["matches"]} == {"Python", "python"}  # original casing preserved
    m = r["matches"][0]
    assert m["line"] == 2 and "APIs" in m["context"]


def test_search_no_match(workspace):
    r = fs_tools.search_in_file("resumes/b.txt", "python")
    assert r["success"] and r["match_count"] == 0 and r["matches"] == []


def test_search_special_characters_are_literal(workspace):
    r = fs_tools.search_in_file("resumes/a.txt", "C++")
    assert r["success"] and r["match_count"] == 1


def test_search_validation_and_missing_file(workspace):
    assert fs_tools.search_in_file("resumes/a.txt", "   ")["error_type"] == "invalid_argument"
    assert fs_tools.search_in_file("resumes/zzz.txt", "x")["error_type"] == "not_found"


def test_search_caps_matches_but_reports_true_count(workspace):
    (workspace / "resumes" / "many.txt").write_text("python " * 120, encoding="utf-8")
    r = fs_tools.search_in_file("resumes/many.txt", "python")
    assert r["match_count"] == 120 and len(r["matches"]) == fs_tools.MAX_SEARCH_MATCHES and r["truncated"]


def test_search_works_on_pdf_and_docx():
    fs_tools.set_base_dir(PROJECT_ROOT)
    assert fs_tools.search_in_file("resumes/resume_john_doe.pdf", "python")["match_count"] >= 3
    assert fs_tools.search_in_file("resumes/resume_priya_sharma.docx", "pytorch")["match_count"] == 1
    assert fs_tools.search_in_file("resumes/resume_alex_chen.txt", "python")["match_count"] == 0


# ----------------------------------------------------------- path security

TRAVERSAL = ["../outside.txt", "resumes/../../outside.txt", "/etc/passwd", "../../etc/passwd"]


@pytest.mark.parametrize("path", TRAVERSAL)
def test_all_tools_block_path_traversal(workspace, path):
    assert fs_tools.read_file(path)["error_type"] == "access_denied"
    assert fs_tools.write_file(path, "pwned")["error_type"] == "access_denied"
    assert fs_tools.search_in_file(path, "root")["error_type"] == "access_denied"
    assert fs_tools.list_files(path)[0]["error_type"] == "access_denied"
    assert not (workspace.parent / "outside.txt").exists()


def test_symlink_escape_is_blocked(workspace, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside")
    (outside / "secret.txt").write_text("top secret")
    try:
        os.symlink(outside, workspace / "link")
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not supported here")
    assert fs_tools.read_file("link/secret.txt")["error_type"] == "access_denied"
    assert fs_tools.write_file("link/new.txt", "x")["error_type"] == "access_denied"


@pytest.mark.parametrize("bad", ["", "   ", "bad\x00name.txt"])
def test_invalid_paths(workspace, bad):
    assert fs_tools.read_file(bad)["success"] is False


def test_tools_never_raise_on_garbage_input(workspace):
    assert fs_tools.read_file(None)["success"] is False  # type: ignore[arg-type]
    assert fs_tools.write_file("output/a.txt", None)["success"] is False  # type: ignore[arg-type]
    assert fs_tools.search_in_file("resumes/a.txt", None)["success"] is False  # type: ignore[arg-type]
