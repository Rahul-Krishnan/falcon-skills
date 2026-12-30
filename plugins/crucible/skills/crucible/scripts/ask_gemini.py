#!/usr/bin/env python3
"""Ask Gemini, through `agy`, to answer one round's question file.

`agy` runs the hooks and starts the MCP servers it finds in the folder it starts in, and in
that folder's repo, even in a repo the user hasn't trusted. So this starts it in the run
directory, never in the repo, and allows reads of the repo by full path.

`agy` resolves the user's relative read rules against the folder it starts in, so they would
stop protecting the repo. So would its own protection for files such as `.env`. This passes both
on as full paths.

Usage: ask_gemini.py <run-dir> <round> [--model NAME]     (from inside the repo)
"""

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

PROJECT_MARKERS = (".git", ".agents", "_agents", ".agent", "_agent")
# The user's rules can be in the CLI's own settings, the ones it shares with the app, or a project.
SETTINGS_FILES = ("antigravity-cli/settings.json", "config/config.json", "config/projects/*.json")
# What agy 1.6.6 refuses to read at the top of its workspace, from the list in its binary.
# These are spelled out because it ignores wildcards in read rules.
PROTECTED = (
    ".env",
    ".env.local",
    ".env.development",
    ".env.production",
    ".env.staging",
    ".npmrc",
    ".pypirc",
    ".netrc",
    ".git-credentials",
    ".git",
    ".vscode",
    ".cache",
)
DENY = ["write_file(*)", "command(*)", "mcp(*)", "execute_url(*)", "download_url(*)"]
PROMPT = (
    "Read {question} and answer it. The repo it's about is at {repo}: open its files by full path. "
    "Be specific, cite concrete patterns or risks, and keep your response to 300-500 words. "
    "State your recommendation clearly."
)


def find_repo(cwd: Path) -> Path:
    try:
        found = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True, text=True
        )
    except FileNotFoundError:
        return cwd
    root = found.stdout.rstrip("\n")
    return Path(root) if found.returncode == 0 and root else cwd


def listed_rules(node: object) -> Iterator[object]:
    """Every rule in a deny or ask list, at any depth: agy's three files nest them differently."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key in ("deny", "ask") and value is not None:
                if not isinstance(value, list):
                    raise ValueError(f"{key} isn't a list")
                yield from value
            else:
                yield from listed_rules(value)
    elif isinstance(node, list):
        for item in node:
            yield from listed_rules(item)


def user_read_rules(bases: list[Path]) -> list[str]:
    """The user's deny and ask rules for reads, as deny rules with full paths.

    Ask rules become deny rules because `agy -p` can't ask, and gives up on the whole answer.
    Raises ValueError if a settings file can't be understood.
    """
    rules = []
    for pattern in SETTINGS_FILES:
        for file in sorted((Path.home() / ".gemini").glob(pattern)):
            try:
                settings = json.loads(file.read_text(encoding="utf-8-sig"))
                if not isinstance(settings, dict):
                    raise ValueError("it isn't a JSON object")
                listed = list(listed_rules(settings))
            except (OSError, ValueError) as error:
                raise ValueError(f"{file} couldn't be read ({error})") from error
            for rule in listed:
                match = re.fullmatch(r"read_file\((.*)\)", str(rule).strip())
                if not match:
                    continue
                path = match.group(1).strip()
                if path in ("*", "~") or path.startswith(("/", "~/")):
                    rules.append(f"read_file({path})")
                else:
                    rules += [f"read_file({base / path})" for base in bases]
    return rules


def covers(rule: str, file: Path) -> bool:
    """Whether a read rule applies to a resolved path. agy follows links in rules, so this does."""
    path = rule.removeprefix("read_file(").removesuffix(")")
    if path == "*":
        return True
    return file.is_relative_to(os.path.realpath(os.path.expanduser(path)))


def main() -> int:
    parser = argparse.ArgumentParser(description="Ask Gemini one round's question.")
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("round", type=int)
    parser.add_argument("--model")
    args = parser.parse_args()

    cwd = Path.cwd()
    repo = find_repo(cwd)
    run_dir = args.run_dir.resolve()
    question = run_dir / f"question-{args.round}.md"
    if not question.is_file():
        print(f"ask_gemini: {question} doesn't exist", file=sys.stderr)
        return 2
    for folder in (run_dir, *run_dir.parents):
        for name in PROJECT_MARKERS:
            if os.path.lexists(folder / name):
                print(
                    f"ask_gemini: not starting agy in {run_dir}, because it could load a project's "
                    f"hooks from {folder / name}. Use a run directory outside any repo.",
                    file=sys.stderr,
                )
                return 2

    try:
        # The run directory counts because agy also applies the user's own rules from there.
        user_rules = user_read_rules([repo, cwd, run_dir])
    except ValueError as error:
        print(
            f"ask_gemini: not starting agy, because {error}, and it may hold rules about files "
            "Gemini mustn't open.",
            file=sys.stderr,
        )
        return 2
    protected = [f"read_file({folder / name})" for folder in (repo, cwd) for name in PROTECTED]
    read_rules = protected + user_rules
    blocking = next((rule for rule in read_rules if covers(rule, question.resolve())), None)
    if blocking:
        print(
            f"ask_gemini: not starting agy, because the rule {blocking} stops it from reading "
            f"{question}. Rules that ask first count, since agy can't ask here.",
            file=sys.stderr,
        )
        return 2
    deny = list(dict.fromkeys(DENY + read_rules))
    settings = {"permissions": {"allow": [f"read_file({repo})"], "deny": deny}}

    command = ["agy", "--settings", json.dumps(settings)]
    if args.model:
        command += ["--model", args.model]
    command += ["-p", PROMPT.format(question=question, repo=repo)]
    os.chdir(run_dir)
    os.environ["PWD"] = str(run_dir)
    try:
        os.execvp("agy", command)
    except FileNotFoundError:
        print("ask_gemini: the agy CLI isn't installed", file=sys.stderr)
        return 127


if __name__ == "__main__":
    sys.exit(main())
