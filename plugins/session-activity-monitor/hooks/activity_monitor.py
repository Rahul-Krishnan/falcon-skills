#!/usr/bin/env python3
"""session-activity-monitor: a PostToolUse hook that notices a session going in circles.

Counts tool calls and nudges Claude, once per threshold, when it sees:

  write thrash      the same file written 6 times, then 12
  search cascade    20 searches, then 40 (Glob, Grep, or a Bash command that runs one)
  subagent sprawl   10 subagents spawned
  large session     the transcript passing 6 MB

These are counted here rather than asked for in a prompt rule because a rule that says
"don't thrash" is exactly the kind a model stops following deep into a long session.
The nudge arrives as additionalContext after the tool has already run, so nothing is
ever blocked. Any failure exits 0 silently.

The main conversation and each subagent have their own write and search counts, so a
nudge reaches whoever earned it. Subagents spawned are counted for the whole session,
and only the main conversation hears about the transcript. Nothing resets the counts
during a session, so the messages state totals and leave the judgment to Claude.

Thresholds can be changed with environment variables (see THRESHOLDS below). 0 turns a
nudge off, and a value that isn't a finite number falls back to the default.
"""

import json
import math
import os
import re
import sys
import tempfile

try:
    import fcntl
except ImportError:  # Windows: parallel calls can lose counts there
    fcntl = None


def setting(name, default):
    """The environment variable as a number of the default's type, or the default."""
    try:
        value = type(default)(os.environ[name])
    except (KeyError, ValueError):
        return default
    return value if math.isfinite(value) else default


THRESHOLDS = {
    "writes": (setting("ACTIVITY_WRITES_WARN", 6), setting("ACTIVITY_WRITES_STOP", 12)),
    "searches": (setting("ACTIVITY_SEARCH_WARN", 20), setting("ACTIVITY_SEARCH_STOP", 40)),
    "subagents": setting("ACTIVITY_SUBAGENTS_WARN", 10),
    "transcript_mb": setting("ACTIVITY_TRANSCRIPT_MB", 6.0),
}
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
SEARCH_TOOLS = {"Glob", "Grep"}
SUBAGENT_TOOLS = {"Task", "Agent"}
# Most installs have no Glob or Grep tool, so Claude searches through Bash. This matches a
# search run as its own step; one after a pipe only filters another command's output.
SEARCH_COMMAND = re.compile(
    r"(?:^|&&|\|\||;|(?<!\|)\n)\s*(?:[ef]?grep|rg|find|fd|ag|git\s+grep)(?=\s|$)")


def state_path(payload):
    """The file holding the counts this call belongs to."""
    parts = [payload.get("session_id") or "nosession"]
    # A subagent shares its parent's session_id and adds an agent_id of its own.
    if payload.get("agent_id") and payload.get("tool_name") not in SUBAGENT_TOOLS:
        parts.append(payload["agent_id"])
    safe = ["".join(ch for ch in str(part) if ch.isalnum() or ch in "-_") or "nosession" for part in parts]
    return os.path.join(tempfile.gettempdir(), f"claude-activity-monitor-{'-'.join(safe)}.json")


def open_state(path):
    """Open the state file, private to this user, and lock it until it is closed."""
    handle = os.fdopen(os.open(path, os.O_RDWR | os.O_CREAT, 0o600), "r+")
    if fcntl:
        fcntl.flock(handle, fcntl.LOCK_EX)
    return handle


def load_state(handle):
    try:
        state = json.load(handle)
    except ValueError:
        state = {}
    if not isinstance(state, dict):
        state = {}
    state.setdefault("writes", {})
    state.setdefault("searches", 0)
    state.setdefault("subagents", 0)
    state.setdefault("warned", [])
    return state


def is_search(tool, tool_input):
    return tool in SEARCH_TOOLS or (
        tool == "Bash" and bool(SEARCH_COMMAND.search(str(tool_input.get("command") or ""))))


def nudges_for(payload, state):
    """Update the counters for one tool call and return the nudges it earns."""
    nudges = []

    def warn_once(key, message):
        if key not in state["warned"]:
            state["warned"].append(key)
            nudges.append(message)

    tool = payload.get("tool_name", "")
    tool_input = payload.get("tool_input") or {}
    where = "by this subagent" if payload.get("agent_id") else "this session"

    if tool in WRITE_TOOLS:
        file_path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
        if file_path:
            count = state["writes"].get(file_path, 0) + 1
            state["writes"][file_path] = count
            name = os.path.basename(file_path)
            warn, stop = THRESHOLDS["writes"]
            if count == warn:
                warn_once(f"write:{file_path}:warn",
                          f"WRITE THRASH: {name} has been written {count} times {where}. "
                          "One consolidated edit, made after rereading the file, often replaces several small ones.")
            elif count == stop:
                warn_once(f"write:{file_path}:stop",
                          f"WRITE THRASH: {name} has been written {count} times {where}. "
                          "That many writes often means the edits have no agreed end state.")
    elif is_search(tool, tool_input):
        state["searches"] += 1
        warn, stop = THRESHOLDS["searches"]
        if state["searches"] == warn:
            warn_once("search:warn",
                      f"SEARCH CASCADE: {warn} searches {where}. One broad pattern usually finds "
                      "more than many narrow ones, and earlier results are still available.")
        elif state["searches"] == stop:
            advice = ("The findings so far may already be enough to report back." if payload.get("agent_id")
                      else "A search subagent can explore without filling this conversation.")
            warn_once("search:stop", f"SEARCH CASCADE: {stop} searches {where}. {advice}")
    elif tool in SUBAGENT_TOOLS:
        state["subagents"] += 1
        if state["subagents"] == THRESHOLDS["subagents"]:
            warn_once("subagents:warn",
                      f"SUBAGENT SPRAWL: {state['subagents']} subagents spawned this session. Fewer, broader "
                      "subagents need less coordination.")

    transcript = payload.get("transcript_path")
    if transcript and not payload.get("agent_id"):
        try:
            size_mb = os.path.getsize(os.path.expanduser(transcript)) / (1024 * 1024)
        except OSError:
            size_mb = 0
        if 0 < THRESHOLDS["transcript_mb"] <= size_mb:
            warn_once("transcript:warn",
                      f"LARGE SESSION: the transcript is about {size_mb:.0f} MB. Compaction drops earlier detail, "
                      "and notes saved to a file survive it.")

    return nudges


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    if not isinstance(payload, dict):
        return 0

    try:
        with open_state(state_path(payload)) as handle:
            state = load_state(handle)
            nudges = nudges_for(payload, state)
            handle.seek(0)
            handle.truncate()
            json.dump(state, handle)
    except OSError:
        return 0  # without saved state, a nudge would repeat on every call

    if nudges:
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": "  ".join(nudges),
            }
        }))
    return 0


if __name__ == "__main__":
    try:
        main()
    except Exception:  # a broken monitor must never disturb the tool call
        pass
    sys.exit(0)
