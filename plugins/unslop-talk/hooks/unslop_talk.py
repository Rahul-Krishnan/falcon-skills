#!/usr/bin/env python3
"""unslop-talk: catch AI writing tells in Claude's replies and feed them back.

Two hooks share this file:

  unslop_talk.py detect   Stop hook. Reads the reply that just ended, checks it against
                          the pattern list, and leaves a note for the next prompt.
  unslop_talk.py inject   UserPromptSubmit hook. Hands that note to Claude as context,
                          so the following reply can drop the habit.

The feedback lands one turn late on purpose: a Stop hook that blocked would make Claude
rewrite every reply, which costs more than the habit does.

Patterns come from, in order: the file named by UNSLOP_TALK_PATTERNS, then
~/.claude/unslop-talk-patterns.json if you keep one, then the patterns.json beside this
script. An entry has either a `regex` or a `check`, which names one of the two checks
that need sentence positions and live here: staccato runs and mic-drop closers.

UNSLOP_TALK_THROTTLE is the minimum number of seconds between notes. Anything that
isn't a finite number means the default, 300.
Every failure exits 0 silently: a style check must never break a session.
"""

import json
import math
import os
import re
import stat
import sys
import tempfile
import time
from pathlib import Path

BUNDLED_PATTERNS = Path(__file__).parent / "patterns.json"
USER_PATTERNS = "~/.claude/unslop-talk-patterns.json"
MIN_REPLY_CHARS = 50
DEFAULT_THROTTLE = 300.0

# A code fence, which may open on a list item's own line.
FENCE = re.compile(r"\s*(?:(?:[*+-]|\d+[.)])\s+)*(`{3,}(?=[^`]*$)|~{3,})")
# A run of N backticks up to the next run of exactly N, within one paragraph.
CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`)(?:(?!\n[ \t]*\n).)+?(?<!`)\1(?!`)", re.S)
CODE = "\ufffc"  # stands in for a code span
NOT_PROSE = "#"  # stands in for a fenced, quoted or table separator line
STRUCTURE = re.compile(r"\s*(?:[*+-]\s|\d+[.)]\s|#|\|)")  # list item, heading, table row
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
# Shape alone would flag closers that carry information, like "Nothing was deleted."
MIC_DROP = re.compile(
    r"(?:(?:and|but|so) )?(?:"
    r"(?:that|this|it)(?:['\u2019]s| is| was) the (?:(?:whole|entire) )?"
    r"(?:story|point|lesson|trick|difference|job|game)"
    r"|(?:that|this|it|which) change[sd] everything|everything change[sd]|nothing else matter(?:s|ed))\.", re.I)
# A short sentence that reports status is not a staccato fragment.
FUNCTIONAL_WORDS = {
    "help", "helps", "work", "works", "working", "pass", "passed", "passes", "passing",
    "fail", "failed", "fails", "failing", "succeed", "succeeded", "succeeds", "fix", "fixed",
    "fixes", "green", "open", "opened", "pushed", "found", "done", "complete", "completed",
    "ready", "check", "run", "running", "install", "installed", "update", "updated", "commit",
    "push", "merge", "merged", "test", "tests", "testing", "build", "builds", "deploy", "deployed",
    "know", "file", "files", "code", "config", "error", "bug", "issue", "change", "changes",
    "result", "results", "output", "please", "thanks", "okay", "ok", "above", "below", "following",
}


def strip_code(text):
    """Replace code, quoted lines and table separators, so none of them is ever flagged."""
    lines, fence = [], None
    for line in text.split("\n"):
        if fence:
            stripped = line.strip()
            if len(stripped) >= len(fence) and not stripped.strip(fence[0]):
                fence = None
            continue
        opening = FENCE.match(line)
        if opening:
            fence = opening[1]
        separator = "|" in line and "-" in line and not line.strip("|:- \t\r")
        if opening or separator or line.lstrip().startswith(">"):
            lines += ["", NOT_PROSE, ""]
        else:
            lines.append(line)
    return CODE_SPAN.sub(CODE, "\n".join(lines))


def reports_status(sentence):
    return any(word.strip(".,!?;:()[]*").lower() in FUNCTIONAL_WORDS for word in sentence.split())


def has_staccato_run(prose):
    """Three or more consecutive sentences of two to five words, within one paragraph."""
    lines = ["" if STRUCTURE.match(line) else line for line in prose.split("\n")]
    for paragraph in re.split(r"\n\s*\n", "\n".join(lines)):
        streak = 0
        for sentence in SENTENCE_END.split(paragraph.strip()):
            short = 1 < len(sentence.split()) < 6
            streak = streak + 1 if short and CODE not in sentence and not reports_status(sentence) else 0
            if streak >= 3:
                return True
    return False


def has_mic_drop(prose):
    """A stock dramatic line as the final sentence."""
    lines = re.split(r"\n\s*\n", prose.strip())[-1].split("\n")
    if any(STRUCTURE.match(line) for line in lines):
        return False
    sentence = SENTENCE_END.split(" ".join(lines).strip())[-1]
    return bool(MIC_DROP.fullmatch(sentence))


CHECKS = {"staccato": has_staccato_run, "mic-drop": has_mic_drop}


def load_patterns():
    """Return [(name, fix, test)] from the first pattern file that has a usable entry."""
    candidates = [os.environ.get("UNSLOP_TALK_PATTERNS"), USER_PATTERNS, BUNDLED_PATTERNS]
    for candidate in candidates:
        if not candidate:
            continue
        try:
            entries = json.loads(Path(candidate).expanduser().read_text(encoding="utf-8"))["patterns"]
        except Exception:  # missing, unreadable or malformed: try the next file
            continue
        loaded = []
        for entry in entries if isinstance(entries, list) else []:
            try:
                if entry.get("check"):
                    test = CHECKS[entry["check"]]
                else:
                    test = re.compile(entry["regex"], re.I if entry.get("flags") == "i" else 0).search
            except Exception:  # one bad entry must not disable the rest
                continue
            loaded.append((entry.get("name") or entry.get("id") or "pattern", entry.get("fix"), test))
        if loaded:
            return loaded
    return []


def find_violations(text):
    """One line for every pattern the reply trips, in list order, without repeats."""
    prose = strip_code(text)
    lines = [f"{name}. {fix}" if fix else f"{name}" for name, fix, test in load_patterns() if test(prose)]
    return list(dict.fromkeys(lines))


def throttle_seconds():
    try:
        value = float(os.environ["UNSLOP_TALK_THROTTLE"])
    except (KeyError, ValueError):
        return DEFAULT_THROTTLE
    return value if math.isfinite(value) else DEFAULT_THROTTLE


def session_file(kind, session_id):
    safe = "".join(ch for ch in str(session_id or "nosession") if ch.isalnum() or ch in "-_") or "nosession"
    uid = os.getuid() if hasattr(os, "getuid") else None
    folder = Path(tempfile.gettempdir()) / f"claude-unslop-talk-{uid}"
    folder.mkdir(mode=0o700, exist_ok=True)
    # In a shared temp directory another user could make this folder first and plant a note in it.
    info = folder.lstat()
    if not stat.S_ISDIR(info.st_mode) or uid not in (None, info.st_uid):
        raise PermissionError(f"{folder} is not a folder of this user")
    return folder / f"{kind}-{safe}"


def detect(payload):
    session_id = payload.get("session_id")
    pickup = session_file("pickup", session_id)
    throttle = session_file("throttle", session_id)
    if pickup.exists():  # never delivered, and about an older reply, so it doesn't count
        pickup.unlink()
        throttle.unlink(missing_ok=True)
    reply = payload.get("last_assistant_message") or ""
    if not isinstance(reply, str) or len(reply) < MIN_REPLY_CHARS:
        return

    try:
        last_fired = float(throttle.read_text())
    except (OSError, ValueError):
        last_fired = 0.0
    # A time in the future means the clock moved backwards, so treat it as never fired.
    if 0 <= time.time() - last_fired < throttle_seconds():
        return

    violations = find_violations(reply)
    if not violations:
        return
    numbered = "\n".join(f"{index}. {line}" for index, line in enumerate(violations, 1))
    # Throttle first: if it can't be written, main() stops here instead of sending every note.
    throttle.write_text(str(time.time()))
    pickup.write_text(
        "UNSLOP-TALK: the user's style checker found AI writing patterns in your last reply. "
        f"Each is listed with its usual fix:\n{numbered}", encoding="utf-8")


def inject(payload):
    pickup = session_file("pickup", payload.get("session_id"))
    try:
        note = pickup.read_text(encoding="utf-8")
        pickup.unlink()
    except OSError:
        return
    if note.strip():
        print(json.dumps({
            "hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": note}
        }))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        # Bytes, because text stdin uses the locale's encoding, which may not be UTF-8.
        payload = json.loads(sys.stdin.buffer.read() or b"{}")
        if not isinstance(payload, dict):
            return 0
        if mode == "detect":
            detect(payload)
        elif mode == "inject":
            inject(payload)
    except Exception:
        pass  # never break the session over a style check
    return 0


if __name__ == "__main__":
    sys.exit(main())
