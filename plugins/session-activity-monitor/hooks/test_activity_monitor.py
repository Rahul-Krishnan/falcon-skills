#!/usr/bin/env python3
"""Tests for activity_monitor.py. Runs the hook as a subprocess, the way Claude Code does.

Usage: python3 plugins/session-activity-monitor/hooks/test_activity_monitor.py
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).parent / "activity_monitor.py"
# Without the user's own thresholds, which would change what the tests see.
BASE_ENV = {name: value for name, value in os.environ.items() if not name.startswith("ACTIVITY_")}


class ActivityMonitorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.session = "session-1"

    def call(self, payload, env=None, session=None):
        """Send one hook payload; return the additionalContext it produced, or ''."""
        if isinstance(payload, dict):
            payload = json.dumps({"session_id": session or self.session, **payload})
        result = subprocess.run(
            [sys.executable, str(HOOK)], input=payload, capture_output=True, text=True,
            env={**BASE_ENV, "TMPDIR": self.tmp, **(env or {})},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        if not result.stdout.strip():
            return ""
        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "PostToolUse")
        return output["additionalContext"]

    def state_file(self):
        return Path(self.tmp, f"claude-activity-monitor-{self.session}.json")

    def write(self, path="/repo/app.py", tool="Edit", **kwargs):
        return self.call({"tool_name": tool, "tool_input": {"file_path": path}}, **kwargs)

    def repeat(self, times, payload, **kwargs):
        return [self.call(payload, **kwargs) for _ in range(times)]

    def test_write_thrash_warns_at_six_then_twelve_and_only_then(self):
        outputs = [self.write() for _ in range(13)]
        fired = {index + 1: text for index, text in enumerate(outputs) if text}
        self.assertEqual(sorted(fired), [6, 12])
        self.assertIn("app.py has been written 6 times this session", fired[6])
        self.assertIn("app.py has been written 12 times this session", fired[12])

    def test_writes_are_counted_per_file(self):
        for index in range(10):
            self.assertEqual(self.write(path=f"/repo/file{index}.py"), "")

    def test_write_and_edit_count_toward_the_same_file(self):
        outputs = [self.write(tool="Write" if index % 2 else "Edit") for index in range(6)]
        self.assertIn("WRITE THRASH", outputs[-1])

    def test_search_cascade_warns_at_twenty_then_forty(self):
        outputs = [self.call({"tool_name": "Grep" if index % 2 else "Glob", "tool_input": {}})
                   for index in range(41)]
        fired = [index + 1 for index, text in enumerate(outputs) if text]
        self.assertEqual(fired, [20, 40])
        self.assertIn("SEARCH CASCADE", outputs[19])
        self.assertIn("A search subagent can", outputs[39])

    def test_bash_commands_that_run_a_search_are_counted(self):
        env = {"ACTIVITY_SEARCH_WARN": "1"}
        for index, (command, counted) in enumerate([
            ("grep -rn foo src", True), ("rg foo", True), ("find . -name '*.py'", True),
            ("git grep foo", True), ("cd /repo && grep -rn foo .", True), ('cd "/my repo"; rg foo', True),
            ("cd repo && ls && grep foo a.py", True), ("ls; find .", True), ("ls\nrg foo", True),
            ("test -f a.py || find . -name a.py", True), ("grep foo a.py && grep bar a.py", True),
            ("ls | grep foo", False), ("ls |\n  grep foo", False), ("git status", False), ("./find-things.sh", False), ("finder", False),
        ]):
            with self.subTest(command=command):
                payload = {"tool_name": "Bash", "tool_input": {"command": command}}
                self.assertEqual("SEARCH CASCADE" in self.call(payload, env=env, session=f"s{index}"), counted)

    def test_a_searching_subagent_is_not_told_to_use_a_subagent(self):
        env = {"ACTIVITY_SEARCH_WARN": "0", "ACTIVITY_SEARCH_STOP": "1"}
        text = self.call({"tool_name": "Grep", "agent_id": "a1"}, env=env)
        self.assertIn("1 searches by this subagent", text)
        self.assertIn("report back", text)

    def test_parallel_calls_are_all_counted(self):
        payload = json.dumps({"session_id": self.session, "tool_name": "Grep", "tool_input": {}})
        calls = [subprocess.Popen([sys.executable, str(HOOK)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  text=True, env={**BASE_ENV, "TMPDIR": self.tmp}) for _ in range(20)]
        for call in calls:
            call.stdin.write(payload)
            call.stdin.close()
        outputs = []
        for call in calls:
            outputs.append(call.stdout.read())
            call.stdout.close()
            call.wait()
        self.assertEqual(sum("SEARCH CASCADE" in text for text in outputs), 1)
        state = json.loads(self.state_file().read_text())
        self.assertEqual(state["searches"], 20)

    def test_subagent_sprawl_warns_once_at_ten_for_either_tool_name(self):
        outputs = [self.call({"tool_name": "Agent" if index % 2 else "Task", "tool_input": {}})
                   for index in range(12)]
        self.assertEqual([index + 1 for index, text in enumerate(outputs) if text], [10])
        self.assertIn("SUBAGENT SPRAWL", outputs[9])

    def test_sessions_keep_separate_counts(self):
        for _ in range(5):
            self.write(session="a")
        self.assertEqual(self.write(session="b"), "")
        self.assertIn("WRITE THRASH", self.write(session="a"))

    def test_a_subagent_has_its_own_write_and_search_counts(self):
        for payload in ({"tool_name": "Edit", "tool_input": {"file_path": "/repo/app.py"}}, {"tool_name": "Grep"}):
            env = {"ACTIVITY_SEARCH_WARN": "6"}
            self.repeat(5, payload, env=env)
            self.assertEqual(self.call({**payload, "agent_id": "a1"}, env=env), "")
            self.assertNotEqual(self.call(payload, env=env), "")

    def test_subagents_spawned_are_counted_across_the_session(self):
        self.repeat(5, {"tool_name": "Agent"})
        self.repeat(4, {"tool_name": "Agent", "agent_id": "a1"})
        self.assertIn("SUBAGENT SPRAWL", self.call({"tool_name": "Agent"}))

    def test_only_the_main_conversation_hears_about_the_transcript(self):
        transcript = Path(self.tmp) / "transcript.jsonl"
        transcript.write_bytes(b"x" * 1024)
        payload = {"tool_name": "Read", "transcript_path": str(transcript)}
        env = {"ACTIVITY_TRANSCRIPT_MB": "0.0001"}
        self.assertEqual(self.call({**payload, "agent_id": "a1"}, env=env), "")
        self.assertIn("LARGE SESSION", self.call(payload, env=env))

    def test_silent_when_the_state_cannot_be_saved(self):
        # A directory in the state file's place makes both the read and the write fail.
        Path(self.tmp, f"claude-activity-monitor-{self.session}.json").mkdir()
        self.assertEqual(self.write(env={"ACTIVITY_WRITES_WARN": "1"}), "")

    def test_large_transcript_warns_once(self):
        transcript = Path(self.tmp) / "transcript.jsonl"
        transcript.write_bytes(b"x" * (7 * 1024 * 1024))
        payload = {"tool_name": "Read", "tool_input": {}, "transcript_path": str(transcript)}
        self.assertIn("LARGE SESSION", self.call(payload))
        self.assertEqual(self.call(payload), "")

    def test_small_or_missing_transcript_is_silent(self):
        transcript = Path(self.tmp) / "transcript.jsonl"
        transcript.write_bytes(b"x" * 1024)
        self.assertEqual(self.call({"tool_name": "Read", "transcript_path": str(transcript)}), "")
        self.assertEqual(self.call({"tool_name": "Read", "transcript_path": "/no/such/file"}), "")

    def test_thresholds_come_from_the_environment(self):
        env = {"ACTIVITY_WRITES_WARN": "2"}
        self.assertEqual(self.write(env=env), "")
        self.assertIn("written 2 times", self.write(env=env))

    def test_a_threshold_that_is_not_a_number_falls_back_to_the_default(self):
        env = {"ACTIVITY_WRITES_WARN": "six", "ACTIVITY_TRANSCRIPT_MB": ""}
        outputs = [self.write(env=env) for _ in range(6)]
        self.assertEqual([index + 1 for index, text in enumerate(outputs) if text], [6])

    def test_zero_turns_every_nudge_off(self):
        env = dict.fromkeys(["ACTIVITY_WRITES_WARN", "ACTIVITY_WRITES_STOP", "ACTIVITY_SEARCH_WARN",
                             "ACTIVITY_SEARCH_STOP", "ACTIVITY_SUBAGENTS_WARN", "ACTIVITY_TRANSCRIPT_MB"], "0")
        for tool in ("Edit", "Grep", "Agent"):
            payload = {"tool_name": tool, "tool_input": {"file_path": "/repo/app.py"}, "transcript_path": str(HOOK)}
            self.assertEqual(self.repeat(3, payload, env=env), [""] * 3)

    def test_a_threshold_that_is_not_finite_falls_back_to_the_default(self):
        transcript = Path(self.tmp) / "transcript.jsonl"
        transcript.write_bytes(b"x" * (7 * 1024 * 1024))
        for value in ("nan", "inf"):
            self.assertIn("LARGE SESSION", self.call(
                {"tool_name": "Read", "transcript_path": str(transcript)},
                env={"ACTIVITY_TRANSCRIPT_MB": value}, session=value))

    @unittest.skipIf(os.name == "nt", "Windows has no file modes")
    def test_the_state_file_is_private(self):
        self.write()
        self.assertEqual(self.state_file().stat().st_mode & 0o777, 0o600)

    def test_other_tools_never_nudge(self):
        self.assertEqual(self.repeat(50, {"tool_name": "Bash", "tool_input": {"command": "ls"}}), [""] * 50)

    def test_malformed_input_exits_zero_and_silent(self):
        for payload in ("", "not json", "[1, 2]", '{"tool_name": "Edit", "tool_input": null}'):
            self.assertEqual(self.call(payload), "")

    def test_corrupt_state_file_is_replaced(self):
        Path(self.tmp, f"claude-activity-monitor-{self.session}.json").write_text("{broken")
        self.assertEqual(self.write(), "")

    def test_a_state_file_of_the_wrong_form_is_silent(self):
        Path(self.tmp, f"claude-activity-monitor-{self.session}.json").write_text('{"writes": []}')
        self.assertEqual(self.write(), "")

    def test_session_id_cannot_escape_the_temp_directory(self):
        self.write(session="../../escape")
        self.assertEqual([p.name for p in Path(self.tmp).iterdir()], ["claude-activity-monitor-escape.json"])


if __name__ == "__main__":
    unittest.main()
