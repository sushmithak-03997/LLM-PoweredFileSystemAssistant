"""Tests for the offline mock engine and the command line interface."""

import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import fs_tools  # noqa: E402
import llm_file_assistant as lfa  # noqa: E402
from mock_provider import MockProvider, extract_keyword  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def workspace(tmp_path):
    """A throw-away copy of the sample resumes so write tests never touch the real project."""
    shutil.copytree(PROJECT_ROOT / "resumes", tmp_path / "resumes")
    fs_tools.set_base_dir(tmp_path)
    yield tmp_path
    fs_tools.set_base_dir(PROJECT_ROOT)


def ask(query: str) -> str:
    return lfa.FileAssistant(MockProvider(), verbose=False).ask(query)


@pytest.mark.parametrize(
    "query,expected",
    [
        ("Find resumes mentioning Python experience", "Python"),
        ("Which candidates know Java?", "Java"),
        ('Search for "machine learning" in the resumes', "machine learning"),
        ("Find resumes with Docker skills", "Docker"),
        ("Who has experience with Kubernetes", "Kubernetes"),
        ("Find resumes mentioning C++", "C++"),
    ],
)
def test_keyword_extraction(query, expected):
    assert extract_keyword(query) == expected


def test_read_all_resumes(workspace):
    answer = ask("Read all resumes in the resumes folder")
    assert "I read 8 of 8 resumes" in answer
    assert "John Doe" in answer and "Priya Sharma" in answer


def test_search_finds_exactly_the_python_resumes(workspace):
    answer = ask("Find resumes mentioning Python experience")
    assert answer.startswith('6 of 8 resumes mention "Python"')
    no_mention_line = answer.split("No mention in:")[1]
    assert "resume_alex_chen.txt" in no_mention_line and "resume_sara_ahmed.docx" in no_mention_line
    assert answer.index("resume_john_doe.pdf") < answer.index("resume_rahul_verma.txt")  # ranked by match count


def test_summary_creates_markdown_file_then_refuses_to_overwrite(workspace):
    answer = ask("Create a summary file for resume_john_doe.pdf")
    target = workspace / "output" / "summary_john_doe.md"
    assert target.exists() and "output/summary_john_doe.md" in answer
    text = target.read_text(encoding="utf-8")
    for expected in ("# Candidate Summary: John Doe", "Senior Backend Engineer", "FastAPI", "Northwind Payments", "Austin"):
        assert expected in text
    again = ask("Create a summary file for resume_john_doe.pdf")
    assert "already exists" in again


@pytest.mark.parametrize("name", ["resume_priya_sharma.docx", "resume_alex_chen.txt"])
def test_summary_works_for_every_format(workspace, name):
    assert "saved a summary" in ask(f"Summarise {name}")


def test_summary_edge_cases(workspace):
    assert "Which resume" in ask("Please write a summary")
    assert "could not read" in ask("Create a summary file for resume_ghost.pdf")


def test_read_one_file_and_sandbox_violation(workspace):
    assert "word" in ask("Read resume_alex_chen.txt") and "ALEX CHEN" in ask("Read resume_alex_chen.txt")
    assert "Access denied" in ask("Read the file ../../etc/passwd")


def test_list_with_extension_filter(workspace):
    answer = ask("List the PDF files")
    assert "Found 3 file(s)" in answer and "resume_alex_chen.txt" not in answer


def test_unknown_request_gets_help_without_tool_calls(workspace):
    assert "mock engine" in ask("Tell me a joke")


def test_conversation_can_continue_after_each_request(workspace):
    assistant = lfa.FileAssistant(MockProvider(), verbose=False)
    assert "8 of 8" in assistant.ask("Read all resumes")
    assert "6 of 8" in assistant.ask("Find resumes mentioning python")
    assert "Found 3" in assistant.ask("List the pdf files")


# ------------------------------------------------------------------ CLI

def test_cli_one_shot_positional_query(workspace, capsys):
    code = lfa.main(["--provider", "mock", "--workspace", str(workspace), "--quiet", "List the PDF files"])
    assert code == 0
    assert "Found 3 file(s)" in capsys.readouterr().out


def test_cli_dash_q_option_and_tool_trace(workspace, capsys):
    lfa.main(["--provider", "mock", "--workspace", str(workspace), "-q", "Find resumes mentioning Python experience"])
    out = capsys.readouterr().out
    assert "tool call: list_files" in out and "tool call: search_in_file" in out


def test_cli_interactive_session(workspace, monkeypatch, capsys):
    inputs = iter(["", "List the PDF files", "reset", "exit"])
    monkeypatch.setattr("builtins.input", lambda _="": next(inputs))
    assert lfa.main(["--provider", "mock", "--workspace", str(workspace), "--interactive", "--quiet"]) == 0
    out = capsys.readouterr().out
    assert "Resume File Assistant" in out and "Found 3 file(s)" in out and "Conversation cleared" in out


def test_demo_script_runs_end_to_end(workspace, monkeypatch, capsys):
    import demo

    monkeypatch.setattr(demo, "ROOT", workspace)
    monkeypatch.setattr("sys.argv", ["demo.py", "--auto", "--delay", "0", "--provider", "mock"])
    assert demo.main() == 0
    out = capsys.readouterr().out
    assert "PART 3 - Safety" in out and "Access denied" in out and "Demo complete" in out
    assert (workspace / "output" / "summary_john_doe.md").exists()
