#!/usr/bin/env python3
"""Update README TODO entries for the main-to-dev Python code changes."""

import difflib
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
README_PATH = ROOT / "README.md"
MARKER = "### 📝 Complete TODO List"
ORIGINAL_DEV_CODE_SHA = "7463fefd0f55ae2ba0b919e06527588022893495"

EXPECTED_CHANGED_PYTHON_FILES = {
    "luffy/deepscaler/utils.py",
    "luffy/verl/verl/protocol.py",
}

EXPECTED_CHANGED_ENTRIES = [
    ("luffy/deepscaler/utils.py", 45, "Add logging for API calls and errors"),
    ("luffy/deepscaler/utils.py", 46, "Support batch processing for multiple prompts"),
    ("luffy/deepscaler/utils.py", 47, "Add timeout configuration for API calls"),
    ("luffy/deepscaler/utils.py", 107, "Implement Vertex AI initialization and authentication"),
    ("luffy/deepscaler/utils.py", 108, "Configure safety settings for content generation"),
    ("luffy/deepscaler/utils.py", 109, "Set up GenerativeModel with proper system instructions"),
    ("luffy/deepscaler/utils.py", 110, "Implement retry logic with exponential backoff"),
    ("luffy/deepscaler/utils.py", 111, "Add comprehensive error handling for API access issues"),
    ("luffy/deepscaler/utils.py", 112, "Handle rate limiting and quota management"),
    ("luffy/deepscaler/utils.py", 113, "Implement response validation and text extraction"),
    ("luffy/deepscaler/utils.py", 114, "Add support for different generation configurations"),
    ("luffy/verl/verl/protocol.py", 114, "Optimize memory usage during tensor reshaping"),
    ("luffy/verl/verl/protocol.py", 115, "Add support for different tensor types and shapes"),
    ("luffy/verl/verl/protocol.py", 136, "Optimize tensor view operations for performance"),
    ("luffy/verl/verl/protocol.py", 137, "Add error handling for invalid batch dimensions"),
    ("luffy/verl/verl/protocol.py", 169, "(zhangchi.usc1992) add consistency check"),
    ("luffy/verl/verl/protocol.py", 265, "we can actually lift this restriction if needed"),
    ("luffy/verl/verl/protocol.py", 351, "(zhangchi.usc1992) whether to copy"),
]

ITEM_RE = re.compile(
    r"^- \[ \] \*\*(?P<path>.+?):(?P<line>\d+)\*\* - (?P<text>.*)$"
)


def git_output(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True)


def parse_readme_items(content: str):
    before, rest = content.split(MARKER, 1)
    next_section = rest.find("\n## ")
    if next_section < 0:
        raise RuntimeError("Could not find section after the complete TODO list")

    todo_body = rest[:next_section]
    suffix = rest[next_section + 1 :]

    items = []
    for line in todo_body.splitlines():
        match = ITEM_RE.match(line)
        if match:
            items.append(
                (
                    match.group("path"),
                    int(match.group("line")),
                    match.group("text"),
                )
            )
    return before, suffix, items


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def parse_python_todos(relative_path: str):
    path = ROOT / relative_path
    todos = []
    pattern = re.compile(
        r"^\s*#\s*TODO\s*"
        r"(?:\((?P<author>[^)]*)\))?\s*[:：]?\s*(?P<text>.*?)\s*$"
    )

    for line_number, source_line in enumerate(path.read_text().splitlines(), start=1):
        match = pattern.match(source_line)
        if not match:
            continue

        text = normalize_text(match.group("text") or "")
        author = match.group("author")
        if author:
            text = normalize_text(f"({author}) {text}")

        if text:
            todos.append((line_number, text))

    return todos


def format_item(item) -> str:
    path, line_number, text = item
    return f"- [ ] **{path}:{line_number}** - {text}"


def main():
    changed_output = git_output(
        "diff",
        "--name-only",
        f"main...{ORIGINAL_DEV_CODE_SHA}",
        "--",
        "*.py",
    )
    changed_files = {
        line.strip() for line in changed_output.splitlines() if line.strip()
    }
    print("Changed Python files between main and the original dev commit:")
    for path in sorted(changed_files):
        print(f"  - {path}")

    if changed_files != EXPECTED_CHANGED_PYTHON_FILES:
        raise RuntimeError(
            "Unexpected changed Python files: "
            f"{sorted(changed_files ^ EXPECTED_CHANGED_PYTHON_FILES)}"
        )

    baseline_readme = git_output("show", "main:README.md")
    before, suffix, baseline_items = parse_readme_items(baseline_readme)
    print(f"Baseline TODO count: {len(baseline_items)}")

    remaining_by_path = {
        path: parse_python_todos(path) for path in sorted(changed_files)
    }

    updated_items = []
    removed_items = []
    for path, _baseline_line, text in baseline_items:
        if path not in changed_files:
            updated_items.append((path, _baseline_line, text))
            continue

        remaining = remaining_by_path.get(path, [])
        for index, (current_line, current_text) in enumerate(remaining):
            if current_text == text:
                remaining.pop(index)
                updated_items.append((path, current_line, text))
                break
        else:
            removed_items.append((path, text))

    added_items = []
    for path, remaining in remaining_by_path.items():
        for line_number, text in remaining:
            added_items.append((path, line_number, text))

    all_items = updated_items + added_items
    all_items.sort(key=lambda item: (item[0], item[1]))

    changed_final_entries = [
        item for item in all_items if item[0] in EXPECTED_CHANGED_PYTHON_FILES
    ]
    print("Final TODO entries in changed files:")
    for item in changed_final_entries:
        print(f"  {item[0]}:{item[1]} - {item[2]}")
    print(f"Removed TODOs: {len(removed_items)}")
    for path, text in removed_items:
        print(f"  - {path}: {text}")
    print(f"Added TODOs: {len(added_items)}")

    if changed_final_entries != EXPECTED_CHANGED_ENTRIES:
        raise RuntimeError(
            "Computed changed-file TODO entries do not match the expected scan."
        )

    expected_count = len(baseline_items) - len(removed_items) + len(added_items)
    if len(all_items) != expected_count:
        raise RuntimeError(
            f"Expected {expected_count} total TODOs, computed {len(all_items)}"
        )

    todo_body = "\n\n" + "\n".join(format_item(item) for item in all_items) + "\n\n"
    new_readme = before + MARKER + todo_body + suffix

    if new_readme == baseline_readme:
        print("README.md is already up to date.")
        return

    README_PATH.write_text(new_readme)
    print(f"Updated README.md with {len(all_items)} TODO items.")
    diff = difflib.unified_diff(
        baseline_readme.splitlines(keepends=True),
        new_readme.splitlines(keepends=True),
        fromfile="main:README.md",
        tofile="dev:README.md",
        n=2,
    )
    print("Updated README diff:")
    print("".join(diff))


if __name__ == "__main__":
    main()
