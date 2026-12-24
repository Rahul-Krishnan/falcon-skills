#!/bin/bash
# Tests for time-tick.sh. Usage: bash plugins/time-tick/hooks/test_time_tick.sh
set -u

HOOK="$(cd "$(dirname "$0")" && pwd)/time-tick.sh"
WORK=$(mktemp -d)  # left for the OS to clear
export TMPDIR="$WORK"

failures=0
check() {  # check <description> <condition...>
  local description="$1"; shift
  if "$@"; then echo "  ok    $description"; else echo "  FAIL  $description"; failures=$((failures + 1)); fi
}
is_json_for() {  # is_json_for <event> <output>
  printf '%s' "$2" | python3 -c '
import json, sys
out = json.load(sys.stdin)["hookSpecificOutput"]
assert out["hookEventName"] == sys.argv[1], out
assert out["additionalContext"].startswith("Current time: "), out
' "$1" 2>/dev/null
}
is_empty() { [ -z "$1" ]; }

payload='{"session_id": "abc-123", "tool_calls": [{"tool_name": "Bash"}]}'

out=$(printf '%s' "$payload" | bash "$HOOK" prompt)
check "prompt mode emits the time as UserPromptSubmit context" is_json_for UserPromptSubmit "$out"
out=$(printf '%s' "$payload" | bash "$HOOK" prompt)
check "prompt mode emits every time, with no throttle" is_json_for UserPromptSubmit "$out"

out=$(printf '%s' "$payload" | bash "$HOOK" tool)
check "tool mode emits on the first call of a session" is_json_for PostToolBatch "$out"
out=$(printf '%s' "$payload" | bash "$HOOK" tool)
check "tool mode is silent again inside the interval" is_empty "$out"

out=$(printf '%s' '{"session_id": "other-session"}' | bash "$HOOK" tool)
check "a different session has its own throttle" is_json_for PostToolBatch "$out"

subagent='{"session_id": "abc-123", "agent_id": "a1", "tool_calls": [{"tool_name": "Bash"}]}'
out=$(printf '%s' "$subagent" | bash "$HOOK" tool)
check "a subagent has its own throttle, separate from its session's" is_json_for PostToolBatch "$out"
out=$(printf '%s' "$subagent" | bash "$HOOK" tool)
check "a subagent is silent again inside the interval" is_empty "$out"

nested='{"session_id": "abc-123", "tool_calls": [{"tool_input": {"session_id": "x", "agent_id": "y"}}]}'
out=$(printf '%s' "$nested" | bash "$HOOK" tool)
check "ids in a tool's own arguments are ignored" is_empty "$out"

out=$(printf '%s' "$payload" | TIME_TICK_INTERVAL=2m bash "$HOOK" tool 2>&1)
check "a TIME_TICK_INTERVAL that isn't a number falls back to the default" is_empty "$out"

out=$(printf '%s' "$payload" | TIME_TICK_INTERVAL=0 bash "$HOOK" tool)
check "TIME_TICK_INTERVAL shortens the interval" is_json_for PostToolBatch "$out"

echo "garbage" > "$WORK/claude-time-tick-abc-123"
out=$(printf '%s' "$payload" | bash "$HOOK" tool)
check "a corrupt stamp file is treated as never having fired" is_json_for PostToolBatch "$out"

echo "$(($(date +%s) + 3600))" > "$WORK/claude-time-tick-abc-123"
out=$(printf '%s' "$payload" | bash "$HOOK" tool)
check "a stamp from the future is treated as never having fired" is_json_for PostToolBatch "$out"

out=$(printf '%s' "$payload" | TMPDIR=/nonexistent bash "$HOOK" tool 2>&1)
check "tool mode is silent when the stamp can't be opened" is_empty "$out"

# A zero file-size limit lets the stamp open but not be written, like a full disk.
out=$(printf '%s' "$payload" | (ulimit -f 0; trap '' XFSZ; TMPDIR="$(mktemp -d)" bash "$HOOK" tool 2>&1))
check "tool mode is silent when the stamp can't be written" is_empty "$out"

out=$(printf 'not json' | bash "$HOOK" tool); status=$?
check "a payload without a session id still exits 0" [ "$status" -eq 0 ]

echo
[ "$failures" -eq 0 ] && echo "all passed" || echo "$failures failed"
exit "$failures"
