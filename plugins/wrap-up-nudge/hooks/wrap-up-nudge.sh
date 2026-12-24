#!/bin/bash
# wrap-up-nudge: tell Claude when you are working late, so it can say so.
# Runs on UserPromptSubmit. Fires inside the late window, at most once an hour per session.
#
#   WRAP_UP_START   hour the window opens, 0-23 (default 22)
#   WRAP_UP_END     hour the window closes, 0-23 (default 6)
#   WRAP_UP_HOUR    override the current hour (for tests)
#
# The window may cross midnight (22 to 6) or not (1 to 5). If both hours are the same,
# it never opens. Always exits 0.

start="${WRAP_UP_START:-22}"
end="${WRAP_UP_END:-6}"
case "$start" in [0-9]|[01][0-9]|2[0-3]) ;; *) start=22 ;; esac
case "$end" in [0-9]|[01][0-9]|2[0-3]) ;; *) end=6 ;; esac
hour="${WRAP_UP_HOUR:-$(date +%H)}"
hour=$((10#$hour))
throttle_seconds=3600

sid=$(sed -n 's/.*"session_id"[[:space:]]*:[[:space:]]*"\([A-Za-z0-9_-]*\)".*/\1/p' 2>/dev/null | head -1)
stamp="${TMPDIR:-/tmp}/claude-wrap-up-nudge-${sid:-nosession}"

if [ "$start" -gt "$end" ]; then
  # Crosses midnight: late evening or early morning.
  { [ "$hour" -ge "$start" ] || [ "$hour" -lt "$end" ]; } || exit 0
else
  { [ "$hour" -ge "$start" ] && [ "$hour" -lt "$end" ]; } || exit 0
fi

now=$(date +%s)
last=$(cat "$stamp" 2>/dev/null || echo 0)
case "$last" in ''|*[!0-9]*) last=0 ;; esac
[ "$last" -gt "$now" ] && last=0  # the clock moved backwards
[ $((now - last)) -lt "$throttle_seconds" ] && exit 0
# Without a stamp there is no throttle, so stay silent if it can't be written.
# Not echo: when its write fails, bash 3.2 prints the text to stdout later.
{ date +%s > "$stamp"; } 2>/dev/null || exit 0

if [ "$hour" -lt 12 ]; then
  message="It is past midnight. The user is working very late; say so once, briefly."
else
  message="It is late (${hour}:00 or after). Consider suggesting a stopping point once, briefly."
fi

printf '{"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": "%s"}}\n' "$message"
exit 0
