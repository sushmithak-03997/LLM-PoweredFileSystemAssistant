"""
mock_provider.py - Offline stand-in for an LLM so the project runs with no API key.

This is NOT a language model. It is a small rule-based planner that recognises a few request
shapes (read all resumes, search a keyword, summarise a resume, list files, read one file).
For each request it plans a sequence of tool calls as a Python generator: it ``yield``s a batch
of ``(tool_name, arguments)`` pairs and receives the parsed results back. It plugs into the
SAME agent loop, validation and tools a real model uses, which makes demos and tests
deterministic and free.

Free-form questions need a real LLM (set a key in .env).
"""

from __future__ import annotations

import re
from typing import Any, Generator, Optional

from llm_file_assistant import LLMProvider, ModelReply, ToolCall

RESUME_DIR = "resumes"
OUTPUT_DIR = "output"
RESUME_EXTENSIONS = {".pdf", ".docx", ".txt"}

FILE_RE = re.compile(r"(?<![\w.-])((?:[\w.-]+/)+[\w.-]+|[\w.-]+\.(?:pdf|docx|txt|md))(?![\w-])", re.IGNORECASE)

STOP_WORDS = {
    "find", "search", "for", "resume", "resumes", "cv", "cvs", "candidate", "candidates", "who", "which",
    "what", "has", "have", "had", "mention", "mentions", "mentioning", "mentioned", "with", "experience",
    "experienced", "skill", "skills", "skilled", "in", "on", "at", "the", "of", "a", "an", "know", "knows",
    "knowing", "anyone", "people", "person", "list", "show", "me", "all", "that", "do", "does", "any",
    "using", "uses", "use", "expertise", "background", "knowledge", "are", "is", "there", "and", "or",
    "to", "my", "our", "folder", "files", "file", "among", "from", "please", "can", "you", "tell", "about",
    "containing", "contain", "contains", "related", "looking", "good", "strong", "work", "worked", "working",
}


def extract_keyword(query: str) -> Optional[str]:
    """Pull the thing being searched for out of a request ("Find resumes mentioning Python" -> "Python")."""
    quoted = re.search(r'["\u201c\u2018\']([^"\u201d\u2019\']+)["\u201d\u2019\']', query)
    if quoted and quoted.group(1).strip():
        return quoted.group(1).strip()
    cleaned = FILE_RE.sub(" ", query)
    words = []
    for token in cleaned.split():
        token = token.strip("?!,;:()[]")
        token = token.rstrip(".")
        if token and token.lower() not in STOP_WORDS:
            words.append(token)
    return " ".join(words) if words else None


def _path_for(name: str) -> str:
    """'resume_x.pdf' -> 'resumes/resume_x.pdf'; anything that already has a folder is left alone."""
    return name if "/" in name else f"{RESUME_DIR}/{name}"


def _resume_files(listing: Any) -> list:
    if not isinstance(listing, list):
        return []
    return [f for f in listing if isinstance(f, dict) and f.get("extension") in RESUME_EXTENSIONS]


# ----------------------------------------------------------------------------- resume parsing

SECTION_NAMES = {"summary", "skills", "experience", "education"}
JOB_RE = re.compile(r"^[^()]+ - [^()]+\(\s*\d{4}.*\)\s*$")


def parse_resume(text: str) -> dict:
    """Split resume text (PDF, DOCX or TXT layout) into name, title, contact and sections."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    sections: dict = {}
    current = None
    header = []
    for line in lines:
        key = line.lower().rstrip(":")
        if key in SECTION_NAMES:
            current = key
            sections[current] = []
        elif current is None:
            header.append(line)
        else:
            sections[current].append(line)
    name = header[0] if header else "Unknown"
    if name.isupper():
        name = name.title()
    title = header[1] if len(header) > 1 else ""
    contact = next((h for h in header[1:] if "@" in h), "")
    if title == contact:
        title = ""
    skills = [s.strip() for s in re.split(r"[,|]", " , ".join(sections.get("skills", []))) if s.strip()]
    jobs = [ln for ln in sections.get("experience", []) if JOB_RE.match(ln)]
    return {
        "name": name,
        "title": title,
        "contact": contact,
        "summary": " ".join(sections.get("summary", [])),
        "skills": skills,
        "jobs": jobs,
        "education": sections.get("education", []),
    }


def build_summary_markdown(doc: dict) -> str:
    info = parse_resume(doc["content"])
    meta = doc["metadata"]
    size = f"{meta['word_count']} words"
    if "page_count" in meta:
        size += f", {meta['page_count']} page(s)"
    out = [f"# Candidate Summary: {info['name']}", ""]
    if info["title"]:
        out.append(f"**Role:** {info['title']}  ")
    if info["contact"]:
        out.append(f"**Contact:** {info['contact']}  ")
    out.append(f"**Source:** `{doc['filepath']}` ({size})")
    out += ["", "## Profile", info["summary"] or "_No summary section found._", ""]
    out += ["## Key Skills", ", ".join(info["skills"]) or "_None listed._", ""]
    out += ["## Experience"] + ([f"- {j}" for j in info["jobs"]] or ["_None listed._"]) + [""]
    out += ["## Education"] + ([f"- {e}" for e in info["education"]] or ["_None listed._"]) + [""]
    out.append("_Generated by Resume File Assistant (offline mock engine)._")
    return "\n".join(out) + "\n"


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}es"


# ----------------------------------------------------------------------------- the provider

HELP_TEXT = (
    "I'm the offline mock engine, not a real language model, so I only understand a few request types:\n"
    "  - Read all resumes in the resumes folder\n"
    "  - Find resumes mentioning Python experience\n"
    "  - Create a summary file for resume_john_doe.pdf\n"
    "  - List the PDF files\n"
    "  - Read resume_alex_chen.txt\n"
    "Add an API key to .env (see .env.example) to use a real LLM for free-form questions."
)

Plan = Generator[list, list, str]


class MockProvider(LLMProvider):
    """Rule-based planner exposed through the same interface as the real providers."""

    name = "mock"

    def __init__(self) -> None:
        self.messages: list = []
        self._gen: Optional[Plan] = None
        self._text = ""
        self._started = False
        self._results: list = []
        self._counter = 0

    def reset(self) -> None:
        self.messages = []
        self._gen = None
        self._text = ""

    def add_user_message(self, text: str) -> None:
        self.messages.append({"role": "user", "content": text})
        plan = self._route(text)
        if isinstance(plan, str):
            self._gen, self._text = None, plan
        else:
            self._gen, self._text = plan, ""
        self._started = False

    def generate(self) -> ModelReply:
        if self._gen is None:
            reply = ModelReply(text=self._text)
            self.messages.append({"role": "assistant", "content": reply.text})
            return reply
        try:
            if not self._started:
                self._started = True
                batch = next(self._gen)
            else:
                batch = self._gen.send(self._results)
        except StopIteration as stop:
            reply = ModelReply(text=stop.value or "")
            self.messages.append({"role": "assistant", "content": reply.text})
            return reply
        calls = []
        for name, args in batch:
            self._counter += 1
            calls.append(ToolCall(f"mock_{self._counter}", name, args))
        self.messages.append({"role": "assistant", "content": [c.name for c in calls]})
        return ModelReply(tool_calls=calls)

    def add_tool_results(self, results: list) -> None:
        import json
        self._results = [json.loads(payload) for _, payload in results]
        self.messages.append({"role": "tool", "content": f"{len(results)} result(s)"})

    # -------------------------------------------------------------------- routing

    def _route(self, query: str):
        q = query.lower()
        named = FILE_RE.search(query)
        filename = named.group(1) if named else None

        if "summar" in q:
            if not filename:
                return "Which resume should I summarise? Name a file such as resume_john_doe.pdf."
            return self._plan_summary(filename)
        if re.search(r"\b(find|search|which|who|mention\w*|know\w*|anyone)\b", q):
            keyword = extract_keyword(query)
            if keyword:
                return self._plan_search(keyword, filename)
        if re.search(r"\b(read|open|show|display|view|cat)\b", q) and re.search(r"\b(all|every|each)\b", q):
            return self._plan_read_all()
        if re.search(r"\b(list|what files|which files|how many)\b", q):
            return self._plan_list(q)
        if filename and re.search(r"\b(read|open|show|display|view|cat)\b", q):
            return self._plan_read_one(filename)
        return HELP_TEXT

    # -------------------------------------------------------------------- plans

    def _plan_read_all(self) -> Plan:
        listing = (yield [("list_files", {"directory": RESUME_DIR})])[0]
        files = _resume_files(listing)
        if not files:
            return f"I found no resumes in {RESUME_DIR}/."
        results = yield [("read_file", {"filepath": f["path"]}) for f in files]
        lines, ok = [], 0
        for f, r in zip(files, results):
            if r.get("success"):
                ok += 1
                info = parse_resume(r["content"])
                role = f", {info['title']}" if info["title"] else ""
                lines.append(f"- {f['name']}: {info['name']}{role} ({r['metadata']['word_count']} words)")
            else:
                lines.append(f"- {f['name']}: could not read ({r.get('error')})")
        return f"I read {ok} of {len(files)} resumes in {RESUME_DIR}/:\n" + "\n".join(lines)

    def _plan_search(self, keyword: str, filename: Optional[str]) -> Plan:
        if filename:
            r = (yield [("search_in_file", {"filepath": _path_for(filename), "keyword": keyword})])[0]
            if not r.get("success"):
                return f"I could not search {filename}: {r.get('error')}"
            if r["match_count"] == 0:
                return f'No - {filename} does not mention "{keyword}".'
            return f'Yes - {filename} mentions "{keyword}" {_plural(r["match_count"], "time")}: {r["matches"][0]["context"]}'
        listing = (yield [("list_files", {"directory": RESUME_DIR})])[0]
        files = _resume_files(listing)
        if not files:
            return f"I found no resumes in {RESUME_DIR}/."
        results = yield [("search_in_file", {"filepath": f["path"], "keyword": keyword}) for f in files]
        hits, misses, failed = [], [], []
        for f, r in zip(files, results):
            if not r.get("success"):
                failed.append(f"{f['name']} ({r.get('error')})")
            elif r["match_count"] > 0:
                hits.append((r["match_count"], f["name"], r["matches"][0]["context"]))
            else:
                misses.append(f["name"])
        hits.sort(key=lambda h: (-h[0], h[1]))  # most mentions first
        out = [f'{len(hits)} of {len(files)} resumes mention "{keyword}":']
        for count, name, context in hits:
            out.append(f"- {name} ({count} {'match' if count == 1 else 'matches'}): {context}")
        if misses:
            out.append("No mention in: " + ", ".join(misses))
        if failed:
            out.append("Could not read: " + ", ".join(failed))
        return "\n".join(out)

    def _plan_summary(self, filename: str) -> Plan:
        path = _path_for(filename)
        doc = (yield [("read_file", {"filepath": path})])[0]
        if not doc.get("success"):
            return f"I could not read {filename}: {doc.get('error')}"
        stem = filename.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        stem = stem[len("resume_"):] if stem.lower().startswith("resume_") else stem
        target = f"{OUTPUT_DIR}/summary_{stem}.md"
        written = (yield [("write_file", {"filepath": target, "content": build_summary_markdown(doc)})])[0]
        if written.get("success"):
            return f"Done - I saved a summary of {filename} to {written['filepath']}."
        if written.get("error_type") == "already_exists":
            return f"The summary file {target} already exists, so I did not overwrite it. Ask me to overwrite it or pick another name."
        return f"I could not save the summary: {written.get('error')}"

    def _plan_list(self, q: str) -> Plan:
        ext = next((f".{e}" for e in ("pdf", "docx", "txt", "md") if re.search(rf"\b{e}\b", q)), None)
        directory = OUTPUT_DIR if re.search(r"\boutput\b", q) else RESUME_DIR
        args = {"directory": directory} if ext is None else {"directory": directory, "extension": ext}
        listing = (yield [("list_files", args)])[0]
        if listing and listing[0].get("success") is False:
            return f"I could not list {directory}/: {listing[0].get('error')}"
        label = f" ({ext})" if ext else ""
        lines = [f"- {f['name']} ({f['size_bytes']} bytes, modified {f['modified']})" for f in listing]
        return f"Found {len(listing)} file(s) in {directory}/{label}:\n" + "\n".join(lines)

    def _plan_read_one(self, filename: str) -> Plan:
        r = (yield [("read_file", {"filepath": _path_for(filename)})])[0]
        if not r.get("success"):
            return f"I could not read {filename}: {r.get('error')}"
        return f"{r['filepath']} ({r['metadata']['word_count']} words):\n\n{r['content']}"
