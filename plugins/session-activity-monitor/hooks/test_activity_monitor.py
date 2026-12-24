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
            env={**os.environ, "TMPDIR": self.tmp, **(env or {})},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        if not result.stdout.strip():
            return ""
        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "PostToolUse")
        return output["additionalContext"]

    def write(self, path="/repo/app.py", tool="Edit", **kwargs):
        return self.call({"tool_name": tool, "tool_input": {"file_path": path}}, **kwargs)

    def repeat(self, times, payload, **kwargs):
        return [self.call(payload, **kwargs) for _ in range(times)]

    def test_write_thrash_warns_at_six_then_twelve_and_only_then(self):
        outputs = [self.write() for _ in range(13)]
        fired = {index + 1: text for index, text in enumerate(outputs) if text}
        self.assertEqual(sorted(fired), [6, 12])
        self.assertIn("app.py has been written 6 times", fired[6])
        self.assertIn("not converging", fired[12])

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
        self.assertIn("subagent", outputs[39])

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
