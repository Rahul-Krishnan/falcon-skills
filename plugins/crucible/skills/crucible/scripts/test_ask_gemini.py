#!/usr/bin/env python3
"""Tests for ask_gemini.py. They put a fake `agy` on PATH, so nothing is sent anywhere."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "ask_gemini.py"
FAKE_AGY = """#!{python}
import json, os, sys
print(json.dumps({{"cwd": os.getcwd(), "pwd": os.environ.get("PWD"), "args": sys.argv[1:]}}))
sys.exit(int(os.environ.get("FAKE_EXIT", "0")))
"""


class AskGeminiTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.repo = self.root / "repo $(touch pwned) `x`"
        self.run_dir = self.root / "run"
        self.bin = self.root / "bin"
        self.home = self.root / "home"
        for folder in (self.repo, self.run_dir, self.bin, self.home):
            folder.mkdir()
        (self.run_dir / "question-1.md").write_text("Which one?")
        agy = self.bin / "agy"
        agy.write_text(FAKE_AGY.format(python=sys.executable))
        agy.chmod(0o755)
        (self.bin / "git").symlink_to(shutil.which("git"))

    def user_settings(self, text, name="antigravity-cli/settings.json", **options):
        path = self.home / ".gemini" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, **options)

    def ask(self, *args, path=None, cwd=None, **env):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *map(str, args)],
            cwd=cwd or self.repo,
            env={
                **os.environ,
                "HOME": str(self.home),
                "PATH": str(path or self.bin),
                "PWD": str(cwd or self.repo),
                **env,
            },
            capture_output=True,
            text=True,
        )

    def call(self, *args, **options):
        result = self.ask(*args, **options)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def permissions(self, **options):
        args = self.call(self.run_dir, 1, **options)["args"]
        return json.loads(args[args.index("--settings") + 1])["permissions"]

    def assert_refused(self, result, text):
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "", "agy must not run")
        self.assertIn(text, result.stderr)

    def test_agy_starts_in_the_run_dir(self):
        call = self.call(self.run_dir, 1)
        self.assertEqual(call["cwd"], str(self.run_dir))
        self.assertEqual(call["pwd"], str(self.run_dir))

    def test_the_repo_is_never_a_workspace(self):
        args = self.call(self.run_dir, 1)["args"]
        self.assertNotIn("--add-dir", args)

    def test_prompt_names_the_question_file_and_the_repo(self):
        args = self.call(self.run_dir, 1)["args"]
        prompt = args[args.index("-p") + 1]
        self.assertIn(str(self.run_dir / "question-1.md"), prompt)
        self.assertIn(str(self.repo), prompt)
        self.assertIn("300-500 words", prompt)
        self.assertNotIn("Which one?", prompt)

    def test_agy_cannot_write_or_act(self):
        deny = self.permissions()["deny"]
        for rule in ("command(*)", "download_url(*)", "execute_url(*)", "mcp(*)", "write_file(*)"):
            self.assertIn(rule, deny)

    def test_files_agy_protects_in_a_workspace_stay_protected(self):
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        sub = self.repo / "web"
        sub.mkdir()
        deny = self.permissions(cwd=sub)["deny"]
        for name in (
            ".env",
            ".env.local",
            ".env.development",
            ".env.production",
            ".env.staging",
            ".npmrc",
            ".pypirc",
            ".netrc",
            ".git-credentials",
            ".git",
            ".vscode",
            ".cache",
        ):
            for folder in (self.repo, sub):
                self.assertIn(f"read_file({folder / name})", deny)

    def test_agy_may_read_the_repo(self):
        self.assertEqual(self.permissions()["allow"], [f"read_file({self.repo})"])

    def test_finds_the_repo_root_from_a_subfolder(self):
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        sub = self.repo / "packages" / "web"
        sub.mkdir(parents=True)
        self.assertEqual(self.permissions(cwd=sub)["allow"], [f"read_file({self.repo})"])
        args = self.call(self.run_dir, 1, cwd=sub)["args"]
        self.assertIn(f"is at {self.repo}:", args[args.index("-p") + 1])

    def test_users_read_rules_still_protect_the_repo(self):
        rules = {
            "deny": ["read_file(secrets/)", "read_file(/abs/x)", "read_file(~/y)", "command(z)"],
            "ask": ["read_file(./private.txt)"],
        }
        self.user_settings(json.dumps({"permissions": rules}))
        deny = self.permissions()["deny"]
        for path in (f"{self.repo}/secrets", f"{self.repo}/private.txt", "/abs/x", "~/y"):
            self.assertIn(f"read_file({path})", deny)
        self.assertNotIn("command(z)", deny)

    def test_a_name_that_starts_with_a_tilde_is_relative(self):
        self.user_settings('{"permissions": {"deny": ["read_file(~private.txt)", "read_file(~)"]}}')
        deny = self.permissions()["deny"]
        self.assertIn(f"read_file({self.repo}/~private.txt)", deny)
        self.assertNotIn("read_file(~private.txt)", deny)
        self.assertIn("read_file(~)", deny)

    def test_a_link_to_itself_is_fine(self):
        (self.repo / ".cache").symlink_to(".cache")
        self.assertIn(f"read_file({self.repo}/.cache)", self.permissions()["deny"])

    def test_relative_rules_cover_the_root_and_the_working_directory(self):
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        sub = self.repo / "web"
        sub.mkdir()
        self.user_settings('{"permissions": {"deny": ["read_file(notes.txt)"]}}')
        deny = self.permissions(cwd=sub)["deny"]
        self.assertIn(f"read_file({self.repo}/notes.txt)", deny)
        self.assertIn(f"read_file({sub}/notes.txt)", deny)

    def test_rules_in_shared_and_project_settings_count(self):
        self.user_settings(
            '{"userSettings": {"globalPermissionGrants": {"deny": ["read_file(shared)"]}}}',
            "config/config.json",
        )
        self.user_settings('{"any": [{"ask": ["read_file(one)"]}]}', "config/projects/1.json")
        self.user_settings('{"deny": ["read_file(two)"]}', "config/projects/2.json")
        deny = self.permissions()["deny"]
        for name in ("shared", "one", "two"):
            self.assertIn(f"read_file({self.repo / name})", deny)

    def test_settings_may_start_with_a_byte_order_mark(self):
        self.user_settings('{"permissions": {"deny": ["read_file(x)"]}}', encoding="utf-8-sig")
        self.assertIn(f"read_file({self.repo / 'x'})", self.permissions()["deny"])

    def test_settings_without_rules_are_fine(self):
        without_settings = self.permissions()
        for text in ("{}", '{"permissions": null}', '{"permissions": {"deny": null}}'):
            with self.subTest(text=text):
                self.user_settings(text)
                self.assertEqual(self.permissions(), without_settings)

    def test_refuses_settings_it_cannot_read(self):
        for text in ("{not json", "[]", '{"permissions": {"deny": "read_file(x)"}}'):
            with self.subTest(text=text):
                self.user_settings(text)
                self.assert_refused(self.ask(self.run_dir, 1), "settings.json")
        self.user_settings("{}")
        self.user_settings("{not json", "config/projects/1.json")
        self.assert_refused(self.ask(self.run_dir, 1), "1.json")

    def test_refuses_when_a_read_rule_blocks_the_question(self):
        link = self.root / "link"
        link.symlink_to(self.run_dir)
        question = self.run_dir / "question-1.md"
        relative = (".", "question-1.md", "../run", "~/../run")
        for path in ("*", "/", self.root, self.run_dir, question, link, *relative):
            for kind in ("deny", "ask"):
                with self.subTest(path=str(path), kind=kind):
                    self.user_settings(json.dumps({"permissions": {kind: [f"read_file({path})"]}}))
                    self.assert_refused(self.ask(self.run_dir, 1), "read_file(")

    def test_rules_that_only_look_like_the_question_are_fine(self):
        for path in (
            f"{self.run_dir}-old",
            self.run_dir / "question-2.md",
            "run",
            "~nobody-here/x",
        ):
            with self.subTest(path=str(path)):
                self.user_settings(json.dumps({"permissions": {"deny": [f"read_file({path})"]}}))
                self.call(self.run_dir, 1)

    def test_wording_matches_the_codex_command_in_the_skill(self):
        skill = (SCRIPT.parent.parent / "SKILL.md").read_text()
        codex = re.search(r'^codex exec .* and answer it\. (.*)"$', skill, re.M).group(1)
        args = self.call(self.run_dir, 1)["args"]
        self.assertTrue(args[args.index("-p") + 1].endswith(codex))

    def test_model_is_passed_on_only_when_given(self):
        self.assertNotIn("--model", self.call(self.run_dir, 1)["args"])
        args = self.call(self.run_dir, 1, "--model", "some-model")["args"]
        self.assertEqual(args[args.index("--model") + 1], "some-model")

    def test_agy_exit_code_is_kept(self):
        self.assertEqual(self.ask(self.run_dir, 1, FAKE_EXIT="7").returncode, 7)

    def test_refuses_a_run_dir_where_agy_would_load_a_projects_config(self):
        for name in (".git", ".agents", "_agents", ".agent", "_agent"):
            for parent in (self.run_dir, self.root):
                with self.subTest(name=name, parent=parent.name):
                    marker = parent / name
                    marker.mkdir()
                    self.assert_refused(self.ask(self.run_dir, 1), name)
                    marker.rmdir()

    def test_refuses_a_run_dir_linked_into_a_repo(self):
        (self.repo / ".git").mkdir()
        inside = self.repo / "run"
        inside.mkdir()
        (inside / "question-1.md").write_text("q")
        link = self.root / "link"
        link.symlink_to(inside)
        self.assert_refused(self.ask(link, 1), ".git")

    def test_refuses_a_missing_question(self):
        self.assert_refused(self.ask(self.run_dir, 2), "question-2.md")

    def test_missing_agy_is_reported(self):
        empty = self.root / "empty"
        empty.mkdir()
        result = self.ask(self.run_dir, 1, path=empty)
        self.assertEqual(result.returncode, 127)
        self.assertIn("agy", result.stderr)


if __name__ == "__main__":
    unittest.main()
