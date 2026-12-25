#!/usr/bin/env python3
"""Tests for state_dir.py."""

import contextlib
import io
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import state_dir


class StateDirTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.parent = Path(tmp.name)
        self.folder = self.parent / f"{state_dir.SKILL}-s1"

    def run_script(self, session="s1"):
        out, err = io.StringIO(), io.StringIO()
        argv = ["state_dir.py", session, "--parent", str(self.parent)]
        with mock.patch("sys.argv", argv), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            code = state_dir.main()
        return code, out.getvalue().strip(), err.getvalue()

    def assert_refused(self, reason, **kwargs):
        code, out, err = self.run_script(**kwargs)
        self.assertEqual((code, out), (1, ""))
        self.assertIn(reason, err)

    def test_the_folder_is_private(self):
        self.assertEqual(self.run_script()[:2], (0, str(self.folder)))
        self.assertEqual(stat.S_IMODE(self.folder.stat().st_mode), 0o700)

    def test_a_second_call_finds_the_same_folder_and_keeps_its_files(self):
        self.run_script()
        (self.folder / "state.json").write_text("{}")
        self.assertEqual(self.run_script()[:2], (0, str(self.folder)))
        self.assertEqual((self.folder / "state.json").read_text(), "{}")

    def test_a_link_is_refused(self):
        target = self.parent / "elsewhere"
        target.mkdir(mode=0o700)
        self.folder.symlink_to(target)
        self.assert_refused("not a folder")

    def test_a_file_is_refused(self):
        self.folder.write_text("")
        self.assert_refused("not a folder")

    def test_a_folder_open_to_others_is_refused(self):
        self.folder.mkdir()
        self.folder.chmod(0o755)
        self.assert_refused("open to other accounts")

    def test_another_accounts_folder_is_refused(self):
        self.run_script()
        with mock.patch("os.getuid", return_value=os.getuid() + 1):
            self.assert_refused("another account")

    def test_a_value_that_is_not_a_session_id_is_refused(self):
        for session in ("", "*", "../s1", "${CLAUDE_SESSION_ID}"):
            with self.subTest(session):
                self.assert_refused("not a session ID", session=session)
        self.assertEqual(list(self.parent.iterdir()), [])

    def test_every_copy_in_the_repo_is_the_same(self):
        script = Path(state_dir.__file__).resolve()
        for copy in script.parents[4].glob("*/skills/*/scripts/state_dir.py"):
            self.assertEqual(copy.read_bytes(), script.read_bytes(), copy)


if __name__ == "__main__":
    unittest.main()
