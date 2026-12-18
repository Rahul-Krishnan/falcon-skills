#!/usr/bin/env python3
"""session-activity-monitor: a PostToolUse hook that notices a session going in circles.

Counts tool calls and nudges Claude, once per threshold, when it sees:

  write thrash      the same file written 6 times, then 12
  search cascade    20 Glob/Grep calls, then 40
  subagent sprawl   10 subagents spawned
  large session     the transcript passing 6 MB, where compaction gets likely

These are counted here rather than asked for in a prompt rule because a rule that says
"don't thrash" is exactly the kind a model stops following deep into a long session.
The nudge arrives as additionalContext after the tool has already run, so nothing is
ever blocked. Any failure exits 0 silently.

The main conversation and each subagent have their own write and search counts, so a
nudge reaches whoever earned it. Subagents spawned are counted for the whole session,
and only the main conversation hears about the transcript.

Thresholds can be changed with environment variables (see THRESHOLDS below). A value
that isn't a number falls back to the default.
"""

import json
import os
import sys
import tempfile


def setting(name, default):
    """The environment variable as a number of the default's type, or the default."""
    try:
        return type(default)(os.environ[name])
    except (KeyError, ValueError):
        return default


THRESHOLDS = {
    "writes": (setting("ACTIVITY_WRITES_WARN", 6), setting("ACTIVITY_WRITES_STOP", 12)),
    "searches": (setting("ACTIVITY_SEARCH_WARN", 20), setting("ACTIVITY_SEARCH_STOP", 40)),
    "subagents": setting("ACTIVITY_SUBAGENTS_WARN", 10),
    "transcript_mb": setting("ACTIVITY_TRANSCRIPT_MB", 6.0),
}
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
SEARCH_TOOLS = {"Glob", "Grep"}
SUBAGENT_TOOLS = {"Task", "Agent"}


def state_path(payload):
    """The file holding the counts this call belongs to."""
    parts = [payload.get("session_id") or "nosession"]
    # A subagent shares its parent's session_id and adds an agent_id of its own.
    if payload.get("agent_id") and payload.get("tool_name") not in SUBAGENT_TOOLS:
        parts.append(payload["agent_id"])
    safe = ["".join(ch for ch in str(part) if ch.isalnum() or ch in "-_") or "nosession" for part in parts]
    return os.path.join(tempfile.gettempdir(), f"claude-activity-monitor-{'-'.join(safe)}.json")


def load_state(path):
    try:
        with open(path) as handle:
            state = json.load(handle)
    except (OSError, ValueError):
        state = {}
    if not isinstance(state, dict):
        state = {}
    state.setdefault("writes", {})
    state.setdefault("searches", 0)
    state.setdefault("subagents", 0)
    state.setdefault("warned", [])
    return state


def nudges_for(payload, state):
    """Update the counters for one tool call and return the nudges it earns."""
    nudges = []

    def warn_once(key, message):
        if key not in state["warned"]:
            state["warned"].append(key)
            nudges.append(message)

    tool = payload.get("tool_name", "")
    tool_input = payload.get("tool_input") or {}

    if tool in WRITE_TOOLS:
        file_path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
        if file_path:
            count = state["writes"].get(file_path, 0) + 1
            state["writes"][file_path] = count
            name = os.path.basename(file_path)
            warn, stop = THRESHOLDS["writes"]
            if count == warn:
                warn_once(f"write:{file_path}:warn",
                          f"WRITE THRASH: {name} has been written {count} times. Stop iterating. "
                          "Read the current file, decide the end state, then make one consolidated edit.")
            elif count == stop:
                warn_once(f"write:{file_path}:stop",
                          f"WRITE THRASH: {name} has been written {count} times and is not converging. "
                          "State the target explicitly before writing it again.")
    elif tool in SEARCH_TOOLS:
        state["searches"] += 1
        warn, stop = THRESHOLDS["searches"]
        if state["searches"] == warn:
            warn_once("search:warn",
                      f"SEARCH CASCADE: {warn} Glob/Grep calls. Batch them: one broad pattern "
                      "beats many narrow ones, and results you already have do not need re-searching.")
        elif state["searches"] == stop:
            warn_once("search:stop",
                      f"SEARCH CASCADE: {stop} Glob/Grep calls. Hand the exploration to one search subagent "
                      "instead of running more searches inline.")
    elif tool in SUBAGENT_TOOLS:
        state["subagents"] += 1
        if state["subagents"] == THRESHOLDS["subagents"]:
            warn_once("subagents:warn",
                      f"SUBAGENT SPRAWL: {state['subagents']} subagents spawned this session. Consolidate into "
                      "fewer, broader ones to cut coordination overhead.")

    transcript = payload.get("transcript_path")
    if transcript and not payload.get("agent_id"):
        try:
            size_mb = os.path.getsize(os.path.expanduser(transcript)) / (1024 * 1024)
        except OSError:
            size_mb = 0
        if size_mb >= THRESHOLDS["transcript_mb"]:
            warn_once("transcript:warn",
                      f"LARGE SESSION: the transcript is about {size_mb:.0f} MB, so compaction is getting likely. "
                      "Write down where things stand, then consider wrapping up or starting a fresh session.")

    return nudges


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    if not isinstance(payload, dict):
        return 0

    path = state_path(payload)
    state = load_state(path)
    nudges = nudges_for(payload, state)
    try:
        with open(path, "w") as handle:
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
