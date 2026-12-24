#!/bin/bash
# time-tick: tell Claude the current time.
#
#   time-tick.sh prompt   UserPromptSubmit: emit the time with every prompt.
#   time-tick.sh tool     PostToolBatch: emit at most once per interval, so a long turn
#                         of tool calls still learns that time has passed. The main
#                         conversation and each subagent have their own timer.
#
# TIME_TICK_INTERVAL sets the tool-mode interval in seconds (default 120).
# Always exits 0: a clock that fails must never block a prompt or a tool call.

mode="${1:-tool}"
interval="${TIME_TICK_INTERVAL:-120}"
case "$interval" in *[!0-9]*) interval=120 ;; esac
now_text=$(date +'%A %Y-%m-%d %H:%M %Z')

emit() {
  printf '{"hookSpecificOutput": {"hookEventName": "%s", "additionalContext": "Current time: %s"}}\n' "$1" "$now_text"
}

if [ "$mode" = "prompt" ]; then
  emit UserPromptSubmit
  exit 0
fi

# The hook payload arrives on stdin. Pull the ids out without needing jq. A tool's
# own arguments can hold a "session_id" too, so drop everything from tool_calls on.
head=$(sed 's/"tool_calls".*//' 2>/dev/null)
field() {
  printf '%s\n' "$head" | sed -n 's/.*"'"$1"'"[[:space:]]*:[[:space:]]*"\([A-Za-z0-9_-]*\)".*/\1/p' | head -1
}
sid=$(field session_id)
aid=$(field agent_id)  # set only inside a subagent, which shares its parent's session_id
stamp="${TMPDIR:-/tmp}/claude-time-tick-${sid:-nosession}${aid:+-$aid}"
now=$(date +%s)
last=$(cat "$stamp" 2>/dev/null || echo 0)
case "$last" in ''|*[!0-9]*) last=0 ;; esac
[ "$last" -gt "$now" ] && last=0  # the clock moved backwards

[ $((now - last)) -lt "$interval" ] && exit 0
# Without a stamp there is no throttle, so stay silent if it can't be written.
# Not echo: when its write fails, bash 3.2 prints the text to stdout later.
{ date +%s > "$stamp"; } 2>/dev/null || exit 0
emit PostToolBatch
exit 0
