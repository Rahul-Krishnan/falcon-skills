#!/usr/bin/env python3
"""Give each unslop-code run its own private state folder, and list the unfinished ones.

  run_state.py new SESSION_ID     create a folder for a new run and print its path
  run_state.py list SESSION_ID    print the session's unfinished runs as JSON: each one's state
                                  file, status, source, files_scanned, modified_files, minutes
                                  since its last update, and whether it was dismissed
  run_state.py dismiss SESSION_ID STATE_FILE
                                  mark an unfinished run as dismissed, so the user isn't asked about
                                  it again. Its state file isn't touched, since it may be damaged or
                                  still in use

Two runs can overlap in one session, eg two subagents cleaning different folders. Creating a
folder either succeeds or fails, so they can't end up sharing one and overwriting each other's
undo copies.
"""

import argparse
import json
import sys
import time
from pathlib import Path

from state_dir import state_dir

FINISHED = {"done", "dismissed", "failed"}


def new_run(session, parent):
    folder = state_dir(session, parent)
    number = 1
    while True:
        run = folder / f"run-{number:03d}"
        try:
            run.mkdir(mode=0o700)
            return run
        except FileExistsError:
            number += 1


def unfinished_runs(session, parent):
    folder = state_dir(session, parent)
    # Versions before 0.1.3 kept state.json, state-2.json and up in the session's folder.
    found = [*sorted(folder.glob("state*.json")), *sorted(folder.glob("run-*/state.json"))]
    runs = []
    for path in found:
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
            status = state["status"]
            if not isinstance(status, str):
                raise TypeError("status is not text")
        except (ValueError, KeyError, TypeError):  # damaged, or cut off mid-write
            state, status = {}, "unreadable"
        if status not in FINISHED:
            runs.append({"state": str(path), "status": status, "source": state.get("source"),
                         "files_scanned": state.get("files_scanned") or [],
                         "modified_files": state.get("modified_files") or [],
                         "minutes_since_update": int((time.time() - path.stat().st_mtime) // 60),
                         "dismissed": dismissal(path).exists()})
    return runs


def dismissal(state_file):
    return state_file.with_name(state_file.name + ".dismissed")


def dismiss(session, parent, state_file):
    if state_file not in [run["state"] for run in unfinished_runs(session, parent)]:
        raise ValueError(f"{state_file} is not an unfinished run in this session")
    dismissal(Path(state_file)).touch(mode=0o600)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("new", "list", "dismiss"))
    parser.add_argument("session")
    parser.add_argument("state_file", nargs="?")
    parser.add_argument("--parent", default="/tmp")
    args = parser.parse_args()
    if (args.command == "dismiss") != (args.state_file is not None):
        parser.error("dismiss needs a STATE_FILE, and the other commands take none")
    try:
        if args.command == "new":
            print(new_run(args.session, args.parent))
        elif args.command == "dismiss":
            dismiss(args.session, args.parent, args.state_file)
        else:
            print(json.dumps(unfinished_runs(args.session, args.parent), indent=2))
    except (OSError, ValueError) as error:
        print(f"{args.command} failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
