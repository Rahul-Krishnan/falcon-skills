#!/bin/bash
# Tests for wrap-up-nudge.sh. Usage: bash plugins/wrap-up-nudge/hooks/test_wrap_up_nudge.sh
set -u
unset WRAP_UP_START WRAP_UP_END

HOOK="$(cd "$(dirname "$0")" && pwd)/wrap-up-nudge.sh"

failures=0
check() {  # check <description> <condition...>
  local description="$1"; shift
  if "$@"; then echo "  ok    $description"; else echo "  FAIL  $description"; failures=$((failures + 1)); fi
}
mentions() {  # mentions <text> <output>: valid UserPromptSubmit JSON whose context contains text
  printf '%s' "$2" | python3 -c '
import json, sys
out = json.load(sys.stdin)["hookSpecificOutput"]
assert out["hookEventName"] == "UserPromptSubmit", out
assert sys.argv[1] in out["additionalContext"], out
' "$1" 2>/dev/null
}
is_empty() { [ -z "$1" ]; }

# Each case gets its own TMPDIR so the hourly throttle never leaks between cases.
run() {  # run <hour> [VAR=value ...]
  local hour="$1"; shift
  printf '%s' '{"session_id": "abc-123"}' | env TMPDIR="$(mktemp -d)" WRAP_UP_HOUR="$hour" "$@" bash "$HOOK"
}

check "silent in the afternoon" is_empty "$(run 15)"
check "silent at 21, an hour before the window" is_empty "$(run 21)"
check "nudges at 22, when the window opens" mentions "It is late" "$(run 22)"
check "nudges at 23" mentions "It is late" "$(run 23)"
check "uses the stronger message after midnight" mentions "past midnight" "$(run 02)"
check "reads 08 and 09 as decimal hours, not octal" is_empty "$(run 08)"
check "silent at 6, when the window closes" is_empty "$(run 06)"

check "WRAP_UP_START moves the opening hour" mentions "It is late" "$(run 20 WRAP_UP_START=20)"
check "WRAP_UP_END moves the closing hour" is_empty "$(run 04 WRAP_UP_END=3)"
check "a window that does not cross midnight fires inside it" \
  mentions "past midnight" "$(run 02 WRAP_UP_START=1 WRAP_UP_END=5)"
check "a window that does not cross midnight is silent outside it" \
  is_empty "$(run 23 WRAP_UP_START=1 WRAP_UP_END=5)"
check "a WRAP_UP_START that isn't an hour falls back to 22" mentions "It is late" "$(run 22 WRAP_UP_START=10pm)"
check "a WRAP_UP_END that isn't an hour falls back to 6" mentions "past midnight" "$(run 05 WRAP_UP_END=24)"
check "the same hour for both means the window never opens" is_empty "$(run 22 WRAP_UP_END=22)"

shared=$(mktemp -d)
first=$(printf '%s' '{"session_id": "abc-123"}' | TMPDIR="$shared" WRAP_UP_HOUR=23 bash "$HOOK")
second=$(printf '%s' '{"session_id": "abc-123"}' | TMPDIR="$shared" WRAP_UP_HOUR=23 bash "$HOOK")
other=$(printf '%s' '{"session_id": "other"}' | TMPDIR="$shared" WRAP_UP_HOUR=23 bash "$HOOK")
check "the first prompt in the window nudges" mentions "It is late" "$first"
check "a second prompt within the hour is silent" is_empty "$second"
check "another session has its own throttle" mentions "It is late" "$other"

echo "$(($(date +%s) + 3600))" > "$shared/claude-wrap-up-nudge-abc-123"
out=$(printf '%s' '{"session_id": "abc-123"}' | TMPDIR="$shared" WRAP_UP_HOUR=23 bash "$HOOK")
check "a stamp from the future is treated as never having fired" mentions "It is late" "$out"
check "silent when the stamp can't be opened" is_empty "$(run 23 TMPDIR=/nonexistent 2>&1)"
# A zero file-size limit lets the stamp open but not be written, like a full disk.
check "silent when the stamp can't be written" is_empty "$(ulimit -f 0; trap '' XFSZ; run 23 2>&1)"

echo
[ "$failures" -eq 0 ] && echo "all passed" || echo "$failures failed"
exit "$failures"
