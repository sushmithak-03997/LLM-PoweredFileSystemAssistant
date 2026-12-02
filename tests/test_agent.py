"""
Tests for llm_file_assistant.py. No network or API key needed: the LLM is replaced by a
scripted fake, so these tests verify OUR code (schemas, validation, loop, history handling).
"""

import inspect
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import fs_tools  # noqa: E402
import llm_file_assistant as lfa  # noqa: E402
from llm_file_assistant import FileAssistant, LLMProvider, ModelReply, ToolCall, execute_tool  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def project():
    fs_tools.set_base_dir(PROJECT_ROOT)
    yield PROJECT_ROOT


class ScriptedProvider(LLMProvider):
    """Replays a fixed list of ModelReply objects and records what the agent sends back."""

    name = "scripted"

    def __init__(self, replies):
        self.replies = list(replies)
        self.messages = []
        self.tool_results = []

    def reset(self):
        self.messages = []

    def add_user_message(self, text):
        self.messages.append({"role": "user", "content": text})

    def generate(self):
        reply = self.replies.pop(0)
        self.messages.append({"role": "assistant", "content": reply})
        return reply

    def add_tool_results(self, results):
        self.tool_results.append(results)
        self.messages.append({"role": "tool", "content": results})


# ------------------------------------------------------------ schemas

def test_every_schema_matches_its_python_function():
    assert {s["name"] for s in lfa.TOOL_SCHEMAS} == set(lfa.TOOL_FUNCTIONS)
    for schema in lfa.TOOL_SCHEMAS:
        fn_params = inspect.signature(lfa.TOOL_FUNCTIONS[schema["name"]]).parameters
        props = schema["parameters"]["properties"]
        assert set(props) == set(fn_params), schema["name"]
        required = {n for n, p in fn_params.items() if p.default is inspect.Parameter.empty}
        assert set(schema["parameters"]["required"]) == required, schema["name"]
        assert len(schema["description"]) > 40


# ------------------------------------------------------------ execute_tool

def test_execute_tool_happy_path(project):
    result = execute_tool("list_files", {"directory": "resumes", "extension": ".pdf"})
    assert [f["name"] for f in result] == [
        "resume_john_doe.pdf", "resume_liam_oconnor.pdf", "resume_maria_garcia.pdf"
    ]


@pytest.mark.parametrize(
    "name,args,error_type",
    [
        ("delete_everything", {}, "unknown_tool"),
        ("read_file", {}, "invalid_arguments"),
        ("read_file", {"filepath": 5}, "invalid_arguments"),
        ("read_file", {"filepath": "x", "bogus": 1}, "invalid_arguments"),
        ("search_in_file", {"filepath": "x", "keyword": "y", "context_chars": True}, "invalid_arguments"),
        ("write_file", {"filepath": "output/a.txt", "content": "x", "overwrite": "yes"}, "invalid_arguments"),
        ("read_file", "not-a-dict", "invalid_arguments"),
        ("read_file", "<invalid JSON from model>", "invalid_arguments"),
    ],
)
def test_execute_tool_rejects_bad_calls(project, name, args, error_type):
    result = execute_tool(name, args)
    assert result["success"] is False and result["error_type"] == error_type


def test_execute_tool_blocks_traversal_from_the_llm(project):
    result = execute_tool("read_file", {"filepath": "../../etc/passwd"})
    assert result["error_type"] == "access_denied"


def test_large_content_is_truncated(project, monkeypatch):
    monkeypatch.setattr(lfa, "MAX_TOOL_CONTENT_CHARS", 100)
    result = execute_tool("read_file", {"filepath": "resumes/resume_john_doe.pdf"})
    assert result["success"] and result["truncated"] and len(result["content"]) == 100
    assert json.dumps(result)  # still serialisable


# ------------------------------------------------------------ agent loop

def test_loop_runs_tools_then_returns_final_text(project):
    provider = ScriptedProvider([
        ModelReply(tool_calls=[ToolCall("1", "list_files", {"directory": "resumes", "extension": ".txt"})]),
        ModelReply(tool_calls=[ToolCall("2", "search_in_file", {"filepath": "resumes/resume_ananya_iyer.txt", "keyword": "python"})]),
        ModelReply(text="Ananya mentions Python."),
    ])
    answer = FileAssistant(provider, verbose=False).ask("Who knows Python?")
    assert answer == "Ananya mentions Python."
    first_payload = json.loads(provider.tool_results[0][0][1])
    assert {f["name"] for f in first_payload} == {
        "resume_alex_chen.txt", "resume_ananya_iyer.txt", "resume_rahul_verma.txt"
    }
    second_payload = json.loads(provider.tool_results[1][0][1])
    assert second_payload["match_count"] >= 2


def test_parallel_tool_calls_all_get_results(project):
    calls = [ToolCall(str(i), "read_file", {"filepath": f"resumes/{n}"}) for i, n in
             enumerate(["resume_alex_chen.txt", "resume_rahul_verma.txt", "missing.txt"])]
    provider = ScriptedProvider([ModelReply(tool_calls=calls), ModelReply(text="done")])
    FileAssistant(provider, verbose=False).ask("read them")
    results = provider.tool_results[0]
    assert [c.id for c, _ in results] == ["0", "1", "2"]
    assert json.loads(results[0][1])["success"] is True
    assert json.loads(results[2][1])["error_type"] == "not_found"  # one failure doesn't stop the others


def test_model_can_recover_from_a_tool_error(project):
    provider = ScriptedProvider([
        ModelReply(tool_calls=[ToolCall("1", "read_file", {"filepath": "resumes/john.pdf"})]),
        ModelReply(tool_calls=[ToolCall("2", "list_files", {"directory": "resumes"})]),
        ModelReply(text="Found it."),
    ])
    assert FileAssistant(provider, verbose=False).ask("read john") == "Found it."
    assert json.loads(provider.tool_results[0][0][1])["error_type"] == "not_found"


def test_end_to_end_summary_file_creation(project):
    target = PROJECT_ROOT / "output" / "_test_summary.md"
    target.unlink(missing_ok=True)
    try:
        provider = ScriptedProvider([
            ModelReply(tool_calls=[ToolCall("1", "read_file", {"filepath": "resumes/resume_john_doe.pdf"})]),
            ModelReply(tool_calls=[ToolCall("2", "write_file", {"filepath": "output/_test_summary.md", "content": "# John Doe\nPython backend"})]),
            ModelReply(text="Saved to output/_test_summary.md"),
        ])
        FileAssistant(provider, verbose=False).ask("summarise john")
        assert target.read_text() == "# John Doe\nPython backend"
    finally:
        target.unlink(missing_ok=True)


def test_iteration_cap_stops_runaway_loops(project):
    forever = [ModelReply(tool_calls=[ToolCall(str(i), "list_files", {"directory": "."})]) for i in range(50)]
    provider = ScriptedProvider(forever)
    answer = FileAssistant(provider, max_iterations=3, verbose=False).ask("loop")
    assert "Stopped after 3" in answer
    assert len(provider.replies) == 47  # exactly 3 model calls were made


def test_failed_turn_is_rolled_back_from_history(project):
    class Flaky(ScriptedProvider):
        def generate(self):
            if not self.replies:
                raise RuntimeError("API down")
            return super().generate()

    provider = Flaky([ModelReply(tool_calls=[ToolCall("1", "list_files", {"directory": "."})])])
    assistant = FileAssistant(provider, verbose=False)
    with pytest.raises(RuntimeError):
        assistant.ask("hello")
    assert provider.messages == []  # no dangling user message / tool call left behind


def test_verbose_logging_shows_tool_calls(project, capsys):
    provider = ScriptedProvider([
        ModelReply(tool_calls=[ToolCall("1", "list_files", {"directory": "resumes"})]),
        ModelReply(text="ok"),
    ])
    FileAssistant(provider, verbose=True).ask("list")
    out = capsys.readouterr().out
    assert "tool call: list_files" in out and "8 file(s)" in out


# ------------------------------------------------------------ real provider adapters (mocked SDK)

def test_anthropic_adapter_formats_messages(project):
    provider = lfa.AnthropicProvider(api_key="test-key")
    sent = {}

    def fake_create(**kwargs):
        sent["kwargs"] = kwargs
        if len(provider.messages) == 1:
            blocks = [
                SimpleNamespace(type="text", text="Let me look."),
                SimpleNamespace(type="tool_use", id="toolu_1", name="list_files", input={"directory": "resumes"}),
            ]
        else:
            blocks = [SimpleNamespace(type="text", text="There are 8 resumes.")]
        return SimpleNamespace(content=blocks)

    provider.client = SimpleNamespace(messages=SimpleNamespace(create=fake_create))
    answer = FileAssistant(provider, verbose=False).ask("how many resumes?")

    assert answer == "There are 8 resumes."
    kw = sent["kwargs"]
    assert kw["system"] == lfa.SYSTEM_PROMPT and {t["name"] for t in kw["tools"]} == set(lfa.TOOL_FUNCTIONS)
    assert all("input_schema" in t for t in kw["tools"])
    tool_result_msg = provider.messages[2]
    assert tool_result_msg["role"] == "user"
    block = tool_result_msg["content"][0]
    assert block["type"] == "tool_result" and block["tool_use_id"] == "toolu_1"
    assert len(json.loads(block["content"])) == 8


def test_openai_adapter_formats_messages_and_handles_bad_json(project):
    provider = lfa.OpenAIProvider(api_key="test-key")
    turn = {"n": 0}

    class Msg:
        def __init__(self, content, tool_calls):
            self.content, self.tool_calls = content, tool_calls

        def model_dump(self, exclude_none=True):
            return {"role": "assistant", "content": self.content, "tool_calls": self.tool_calls}

    def fake_create(**kwargs):
        turn["n"] += 1
        if turn["n"] == 1:
            calls = [
                SimpleNamespace(id="c1", function=SimpleNamespace(name="list_files", arguments='{"directory": "resumes"}')),
                SimpleNamespace(id="c2", function=SimpleNamespace(name="read_file", arguments="{not json")),
            ]
            msg = Msg(None, calls)
        else:
            msg = Msg("All done.", None)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])

    provider.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=fake_create)))
    assert FileAssistant(provider, verbose=False).ask("go") == "All done."

    tool_msgs = [m for m in provider.messages if m["role"] == "tool"]
    assert [m["tool_call_id"] for m in tool_msgs] == ["c1", "c2"]
    assert len(json.loads(tool_msgs[0]["content"])) == 8
    assert json.loads(tool_msgs[1]["content"])["error_type"] == "invalid_arguments"
    assert provider.messages[0]["role"] == "system"


def test_create_provider_without_keys_falls_back_to_mock_with_notice(monkeypatch, capsys):
    for env in lfa.API_KEY_ENV.values():
        monkeypatch.delenv(env, raising=False)
    provider = lfa.create_provider()
    assert provider.name == "mock"
    assert "MOCK engine" in capsys.readouterr().err


@pytest.mark.parametrize("name", ["anthropic", "openai", "groq"])
def test_explicit_provider_without_key_is_a_clear_error(monkeypatch, name):
    monkeypatch.delenv(lfa.API_KEY_ENV[name], raising=False)
    with pytest.raises(SystemExit, match=lfa.API_KEY_ENV[name]):
        lfa.create_provider(name)


def test_auto_detection_prefers_first_available_key(monkeypatch):
    for env in lfa.API_KEY_ENV.values():
        monkeypatch.delenv(env, raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    assert lfa.create_provider().name == "groq"
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    assert lfa.create_provider().name == "openai"


def test_groq_uses_openai_protocol_with_groq_endpoint(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    provider = lfa.create_provider("groq")
    assert isinstance(provider, lfa.OpenAIProvider) and isinstance(provider, lfa.GroqProvider)
    assert "api.groq.com" in str(provider.client.base_url)
    assert provider.model == lfa.DEFAULT_MODELS["groq"]
    assert provider.messages[0]["role"] == "system"


def test_unknown_provider_name():
    with pytest.raises(SystemExit):
        lfa.create_provider("skynet")
