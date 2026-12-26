#!/usr/bin/env python3
"""Tests for run_state.py."""

import json
import os
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SCRIPT = Path(__file__).with_name("run_state.py")


class RunStateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.parent = Path(tmp.name)

    def run_script(self, command, session="s1", *args):
        command = [sys.executable, SCRIPT, command, session, *args, "--parent", self.parent]
        return subprocess.run(command, capture_output=True, text=True)

    def new(self, session="s1", **state):
        result = self.run_script("new", session)
        self.assertEqual(result.returncode, 0, result.stderr)
        folder = Path(result.stdout.strip())
        if state:
            (folder / "state.json").write_text(json.dumps(state))
        return folder

    def unfinished(self):
        result = self.run_script("list")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_runs_started_together_get_separate_private_folders(self):
        with ThreadPoolExecutor(8) as pool:
            folders = list(pool.map(lambda _: self.new(), range(16)))
        self.assertEqual(len(set(folders)), 16)
        for folder in folders:
            self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700)

    def test_only_this_sessions_unfinished_runs_are_listed(self):
        for status in ("done", "dismissed", "failed"):
            self.new(status=status)
        self.new("s2", status="fixing")
        self.new()  # no state file yet
        run = self.new(status="fixing", source="src/", files_scanned=["/a", "/b"],
                       modified_files=["/a"], original_content={"/a": "secret"})
        self.assertEqual(self.unfinished(), [{"state": str(run / "state.json"), "status": "fixing",
                                              "source": "src/", "files_scanned": ["/a", "/b"],
                                              "modified_files": ["/a"], "minutes_since_update": 0,
                                              "dismissed": False}])

    def test_a_run_shows_how_long_ago_it_was_updated(self):
        state_file = self.new(status="fixing") / "state.json"
        updated = time.time() - 45.5 * 60
        os.utime(state_file, (updated, updated))
        self.assertEqual(self.unfinished()[0]["minutes_since_update"], 45)

    def test_a_damaged_state_file_is_listed_as_unreadable(self):
        for content in ('{"status": "fix', "[]", "{}", '{"status": []}', '{"status": {}}'):
            (self.new() / "state.json").write_text(content)
        self.assertEqual([run["status"] for run in self.unfinished()], ["unreadable"] * 5)

    def test_a_dismissed_run_is_flagged_and_keeps_its_state_file(self):
        damaged, active = self.new() / "state.json", self.new(status="fixing") / "state.json"
        damaged.write_text('{"status": "fix')
        result = self.run_script("dismiss", "s1", damaged)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual({run["state"]: run["dismissed"] for run in self.unfinished()},
                         {str(damaged): True, str(active): False})
        self.assertEqual(damaged.read_text(), '{"status": "fix')

    def test_only_an_unfinished_run_in_this_session_can_be_dismissed(self):
        others = [self.new("s2", status="fixing") / "state.json",
                  self.new(status="done") / "state.json", self.parent / "elsewhere.json"]
        for path in others:
            result = self.run_script("dismiss", "s1", path)
            self.assertEqual(result.returncode, 1)
            self.assertIn("not an unfinished run", result.stderr)
            self.assertFalse(path.with_name(path.name + ".dismissed").exists())

    def test_state_files_from_older_versions_are_listed(self):
        session_folder = self.new().parent
        for name in ("state.json", "state-2.json"):
            (session_folder / name).write_text('{"status": "verifying"}')
        self.assertEqual({Path(run["state"]).name for run in self.unfinished()},
                         {"state.json", "state-2.json"})

    def test_a_value_that_is_not_a_session_id_is_refused(self):
        for command in ("new", "list"):
            result = self.run_script(command, "../s1")
            self.assertEqual((result.returncode, result.stdout), (1, ""))
            self.assertIn("not a session ID", result.stderr)


if __name__ == "__main__":
    unittest.main()
