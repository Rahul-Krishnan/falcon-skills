#!/usr/bin/env python3
"""Create this skill's private state folder for a session, or find it again, and print its path.

  state_dir.py SESSION_ID

Files that Claude's Write tool creates in /tmp can be read by other accounts, and it can't set
permissions. Keeping them in a folder that only its owner can open covers that.

context-contradiction-checker and unslop-code ship the same copy of this script. The folder is
named after the skill directory the script sits in.
"""

import argparse
import os
import re
import stat
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1].name


def state_dir(session, parent):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", session):
        raise ValueError(f"{session!r} is not a session ID")
    folder = Path(parent) / f"{SKILL}-{session}"
    try:
        folder.mkdir(mode=0o700)
    except FileExistsError:
        # Anyone can create names in /tmp, so don't trust what is already there.
        found = folder.lstat()
        if not stat.S_ISDIR(found.st_mode):
            raise ValueError(f"{folder} exists and is not a folder") from None
        if found.st_uid != os.getuid():
            raise ValueError(f"{folder} belongs to another account") from None
        if stat.S_IMODE(found.st_mode) & 0o077:
            raise ValueError(f"{folder} is open to other accounts") from None
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("session")
    parser.add_argument("--parent", default="/tmp")
    args = parser.parse_args()
    try:
        print(state_dir(args.session, args.parent))
    except (OSError, ValueError) as error:
        print(f"no state folder: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
