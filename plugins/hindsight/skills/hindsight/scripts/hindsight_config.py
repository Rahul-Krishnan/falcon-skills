#!/usr/bin/env python3
"""Decide which files hindsight may edit, back them up, and collect them for scanning.

  hindsight_config.py resolve          print the resolved config as JSON
  hindsight_config.py backup FILE      copy FILE into today's backups and print the copy's path
  hindsight_config.py collect --out-dir DIR
                                       copy the rule, context and standard files into a run's
                                       folder for the no-subagent fallback, with a manifest
  hindsight_config.py count            print how many transcripts and fingerprints exist
  hindsight_config.py new-run ID       create a private folder for a run in session ID and
                                       print its path
  hindsight_config.py latest-run ID    print the state file of session ID's newest run, or
                                       nothing if that run is finished

`resolve` reports one of three statuses. "missing" (no config file) and "ok" list the files
hindsight may edit in `rule_files`. "invalid" means the config exists but can't be used, and
lists none: the user tried to say which files are theirs to edit, so guessing is not safe.
`missing_files` lists configured files that don't exist, which usually means a mistyped path.
"""

import argparse
import datetime
import json
import os
import re
import sys
from pathlib import Path

STATE_DIR = Path("~/.claude/hindsight").expanduser()
CONFIG = STATE_DIR / "config.json"
DEFAULT_RULE_FILE = "~/.claude/CLAUDE.md"
DEFAULT_PURPOSE = "all standing rules"


def same_file(first, second):
    """Whether two paths name one file, including spellings that differ only in case."""
    try:
        return os.path.samefile(first, second)
    except OSError:  # one of them doesn't exist
        return os.path.realpath(first).casefold() == os.path.realpath(second).casefold()


def write_private(path, content):
    """Create path readable by its owner only. Raises FileExistsError if it exists."""
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with open(descriptor, "wb") as handle:
        handle.write(content)


def absolute(value, field):
    if not isinstance(value, str) or not value:
        raise ValueError(f"'{field}' paths must be non-empty strings")
    path = os.path.expanduser(value)
    if not os.path.isabs(path):
        raise ValueError(f"'{field}' path {value!r} must be absolute or start with ~/")
    os.path.realpath(path)  # raises ValueError on a string that can't be a path
    return os.path.normpath(path)


def parse(config):
    if not isinstance(config, dict):
        raise ValueError("the config must be a JSON object")
    unknown = sorted(config.keys() - {"rule_files", "context_files"})
    if unknown:
        raise ValueError(f"unknown keys: {', '.join(map(repr, unknown))}")

    rules = config.get("rule_files", {DEFAULT_RULE_FILE: DEFAULT_PURPOSE})
    if not isinstance(rules, dict) or not all(isinstance(p, str) for p in rules.values()):
        raise ValueError("'rule_files' must map each path to a description")
    context = config.get("context_files", [])
    if not isinstance(context, list):
        raise ValueError("'context_files' must be a list of paths")

    context_files = [absolute(path, "context_files") for path in context]
    rule_files = {absolute(path, "rule_files"): purpose for path, purpose in rules.items()}
    rule_files = {path: purpose for path, purpose in rule_files.items()
                  if not any(same_file(path, protected) for protected in context_files)}
    default = os.path.expanduser(DEFAULT_RULE_FILE)
    return {
        "rule_files": rule_files,
        "context_files": context_files,
        "missing_files": [path for path in [*rule_files, *context_files]
                          if not os.path.exists(path) and not same_file(path, default)],
    }


def resolve():
    if not os.path.lexists(CONFIG):
        return {"status": "missing", "error": None, **parse({})}
    try:
        parsed = parse(json.loads(CONFIG.read_text(encoding="utf-8")))
    except (OSError, ValueError, RecursionError) as error:
        return {"status": "invalid", "error": f"{CONFIG}: {error}",
                "rule_files": {}, "context_files": [], "missing_files": []}
    return {"status": "ok", "error": None, **parsed}


def backup(source):
    """Copy source under backups/<date>/, mirroring its full path. Never overwrites."""
    source = Path(os.path.abspath(os.path.expanduser(source)))
    if not source.exists():
        if any(same_file(source, path) for path in resolve()["missing_files"]):
            raise FileNotFoundError(f"{source} is in the config but does not exist")
        print(f"{source} does not exist yet, so there is nothing to back up", file=sys.stderr)
        return
    target = STATE_DIR / "backups" / datetime.date.today().isoformat() / source.relative_to("/")
    target.parent.mkdir(parents=True, exist_ok=True)
    content = source.read_bytes()
    copy, number = target, 0
    while True:
        try:
            write_private(copy, content)
            break
        except FileExistsError:
            number += 1
            copy = target.with_name(f"{target.name}.{number}")
    print(copy)


def collect(out_dir):
    """Copy every file worth scanning to out_dir; the manifest maps source path to copy."""
    out_dir = Path(out_dir)
    for stale in out_dir.glob("hindsight_ws_*"):
        stale.unlink()

    config = resolve()
    if config["error"]:
        print(f"Config ignored: {config['error']}", file=sys.stderr)
    project = next((p for p in ("CLAUDE.md", ".claude/CLAUDE.md") if os.path.isfile(p)), None)
    candidates = [*config["rule_files"], *config["context_files"],
                  os.path.expanduser("~/.claude/CLAUDE.md"), os.path.expanduser("~/AGENTS.md")]
    if project:
        candidates.append(os.path.abspath(project))

    manifest = {}
    for source in candidates:
        if not os.path.isfile(source) or any(same_file(source, done) for done in manifest):
            continue
        copy = out_dir / f"hindsight_ws_{len(manifest) + 1:02d}_{Path(source).name}"
        write_private(copy, Path(source).read_bytes())
        manifest[source] = str(copy)
    write_private(out_dir / "hindsight_ws_manifest.json", json.dumps(manifest, indent=2).encode())


def entries(directory):
    """List a directory, or nothing if it doesn't exist. Path.glob would also hide a denied read."""
    try:
        with os.scandir(directory) as found:
            return list(found)
    except FileNotFoundError:
        return []


def count():
    """Count session files. A script, because `ls` outside the project can't be pre-approved."""
    projects = [entry for entry in entries(Path("~/.claude/projects").expanduser())
                if entry.is_dir()]
    return {"transcripts": sum(entry.name.endswith(".jsonl")
                               for project in projects for entry in entries(project.path)),
            "fingerprints": sum(entry.name.endswith(".json")
                                for entry in entries(STATE_DIR / "fingerprints"))}


def unfinished(path):
    """Whether a state file has steps left. One that can't be parsed was cut off mid-run."""
    try:
        steps = json.loads(Path(path).read_text(encoding="utf-8"))["steps"].values()
    except (ValueError, KeyError, TypeError, AttributeError):
        return True
    return any(step not in ("done", "skipped") for step in steps)


def run_prefix(session):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", session):
        raise ValueError(f"{session!r} is not a session ID")
    return f"hindsight-{session}-"


def new_run(session, state_dir):
    """Create a run's folder, closed to other accounts because it holds findings."""
    prefix = run_prefix(session)
    while True:
        started = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        folder = Path(state_dir) / f"{prefix}{started}"
        try:
            folder.mkdir(mode=0o700)
            return folder
        except FileExistsError:
            continue


def latest_run(session, state_dir):
    prefix = run_prefix(session)
    runs = [entry for entry in entries(state_dir)
            if entry.name.startswith(prefix) and entry.is_dir(follow_symlinks=False)
            and entry.stat(follow_symlinks=False).st_uid == os.getuid()]
    if not runs:
        return None
    # Only the newest: an older unfinished run was abandoned, not interrupted.
    state = Path(max(runs, key=lambda entry: entry.name).path) / "state.json"
    return state if state.exists() and unfinished(state) else None


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("resolve")
    commands.add_parser("backup").add_argument("file")
    commands.add_parser("collect").add_argument("--out-dir", required=True)
    commands.add_parser("count")
    for name in ("new-run", "latest-run"):
        run = commands.add_parser(name)
        run.add_argument("session")
        run.add_argument("--state-dir", default="/tmp")
    args = parser.parse_args()

    try:
        if args.command == "resolve":
            print(json.dumps(resolve(), indent=2))
        elif args.command == "backup":
            backup(args.file)
        elif args.command == "count":
            print(json.dumps(count()))
        elif args.command == "new-run":
            print(new_run(args.session, args.state_dir))
        elif args.command == "latest-run":
            print(latest_run(args.session, args.state_dir) or "")
        else:
            collect(args.out_dir)
    except (OSError, ValueError) as error:
        print(f"{args.command} failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
