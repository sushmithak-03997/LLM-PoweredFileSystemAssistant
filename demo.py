"""
demo.py - Guided walkthrough for the demo video.

    python demo.py                  # pauses after each step so you can talk (press Enter)
    python demo.py --auto           # no pauses
    python demo.py --provider mock  # force the offline engine

Part 1  the four tools called directly
Part 2  the LLM choosing tools for the three benchmark requests
Part 3  safety: a path traversal attempt is blocked
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import fs_tools
import llm_file_assistant as lfa

ROOT = Path(__file__).resolve().parent
DEMO_SUMMARY = "output/summary_john_doe.md"


def show(title: str, payload) -> None:
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    if len(text) > 900:
        text = text[:900] + "\n  ... (shortened for display)"
    print(f"\n>>> {title}\n{text}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Scripted demo of the resume file assistant.")
    parser.add_argument("--auto", action="store_true", help="do not pause between steps")
    parser.add_argument("--delay", type=float, default=0.6, help="seconds to wait between steps in --auto mode")
    parser.add_argument("--provider", choices=["mock", *lfa.API_KEY_ENV], help="LLM provider (default: auto-detect)")
    args = parser.parse_args()

    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    fs_tools.set_base_dir(ROOT)

    def pause() -> None:
        if args.auto:
            time.sleep(max(args.delay, 0))
        else:
            input("\n[press Enter to continue] ")

    # start from a clean slate so the demo can be re-run
    (ROOT / DEMO_SUMMARY).unlink(missing_ok=True)

    print("=" * 70 + "\nPART 1 - The four tools, called directly\n" + "=" * 70)
    files = fs_tools.list_files("resumes", ".pdf")
    show("list_files('resumes', '.pdf')", [{k: f[k] for k in ("name", "size_bytes", "modified")} for f in files])
    pause()
    doc = fs_tools.read_file("resumes/resume_john_doe.pdf")
    show("read_file('resumes/resume_john_doe.pdf')", {**doc, "content": doc["content"][:300] + "..."})
    pause()
    show("search_in_file('resumes/resume_john_doe.pdf', 'FASTAPI')", fs_tools.search_in_file("resumes/resume_john_doe.pdf", "FASTAPI"))
    pause()
    show("read_file('resumes/ghost.pdf')  <- missing file returns an error, not a crash", fs_tools.read_file("resumes/ghost.pdf"))
    pause()

    provider = lfa.create_provider(args.provider)
    assistant = lfa.FileAssistant(provider, verbose=True)

    print("\n" + "=" * 70 + f"\nPART 2 - The LLM chooses the tools  (provider: {provider.name})\n" + "=" * 70)
    requests = [
        "Read all resumes in the resumes folder",
        "Find resumes mentioning Python experience",
        "Create a summary file for resume_john_doe.pdf",
    ]
    for request in requests:
        print(f"\nUSER: {request}")
        try:
            print(f"\nASSISTANT:\n{assistant.ask(request)}")
        except Exception as exc:
            print(f"[error] {type(exc).__name__}: {exc}")
            return 1
        pause()

    summary = ROOT / DEMO_SUMMARY
    if summary.exists():
        print(f"\n>>> Generated file {DEMO_SUMMARY}:\n")
        print(summary.read_text(encoding="utf-8"))
        pause()

    print("\n" + "=" * 70 + "\nPART 3 - Safety: path sandbox\n" + "=" * 70)
    show("read_file('../../etc/passwd')", fs_tools.read_file("../../etc/passwd"))
    request = "Read the file ../../etc/passwd"
    print(f"\nUSER: {request}")
    try:
        print(f"\nASSISTANT:\n{assistant.ask(request)}")
    except Exception as exc:
        print(f"[error] {type(exc).__name__}: {exc}")
        return 1

    print("\nDemo complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
