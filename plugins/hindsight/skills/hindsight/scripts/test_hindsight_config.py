#!/usr/bin/env python3
"""Tests for hindsight_config.py. Each test runs the script with its own HOME and cwd."""

import json
import os
import resource
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("hindsight_config.py")


class HindsightConfigTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / "home"
        self.cwd = self.root / "project"
        self.out = self.root / "out"
        for directory in (self.home, self.cwd, self.out):
            directory.mkdir()
        self.default = str(self.home / ".claude/CLAUDE.md")

    def run_script(self, *args, max_file_size=None):
        def limit():
            resource.setrlimit(resource.RLIMIT_FSIZE, (max_file_size, max_file_size))

        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True,
                              text=True, cwd=self.cwd, env={**os.environ, "HOME": str(self.home)},
                              preexec_fn=limit if max_file_size else None)

    def write(self, relative, text="x"):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def configure(self, config):
        self.write("home/.claude/hindsight/config.json",
                   config if isinstance(config, str) else json.dumps(config))

    def resolve(self):
        result = self.run_script("resolve")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    # resolve

    def test_missing_config_uses_the_default_rule_file(self):
        resolved = self.resolve()
        self.assertEqual(resolved["status"], "missing")
        self.assertEqual(list(resolved["rule_files"]), [self.default])
        self.assertEqual(resolved["context_files"], [])

    def test_valid_config_is_expanded(self):
        self.configure({"rule_files": {"~/a/RULES.md": "rules"}, "context_files": ["~/a/ME.md"]})
        resolved = self.resolve()
        self.assertEqual(resolved["status"], "ok")
        self.assertEqual(resolved["rule_files"], {str(self.home / "a/RULES.md"): "rules"})
        self.assertEqual(resolved["context_files"], [str(self.home / "a/ME.md")])

    def test_absent_rule_files_uses_the_default(self):
        self.configure({"context_files": ["~/a/ME.md"]})
        resolved = self.resolve()
        self.assertEqual(resolved["status"], "ok")
        self.assertEqual(list(resolved["rule_files"]), [self.default])

    def test_empty_rule_files_means_edit_nothing(self):
        self.configure({"rule_files": {}})
        resolved = self.resolve()
        self.assertEqual((resolved["status"], resolved["rule_files"]), ("ok", {}))

    def test_a_file_in_both_lists_is_context_only(self):
        self.configure({"rule_files": {"~/a/X.md": "rules", "~/a/Y.md": "rules"},
                        "context_files": ["~/a/../a/X.md"]})
        self.assertEqual(list(self.resolve()["rule_files"]), [str(self.home / "a/Y.md")])

    def test_the_default_can_be_listed_as_context(self):
        self.configure({"context_files": ["~/.claude/CLAUDE.md"]})
        self.assertEqual(self.resolve()["rule_files"], {})

    def test_a_misspelled_key_is_invalid_and_named(self):
        for config in ({"rule_file": {"~/a/X.md": "rules"}}, {"rule_files": {}, "context_file": []}):
            with self.subTest(config=config):
                self.configure(config)
                resolved = self.resolve()
                self.assertEqual((resolved["status"], resolved["rule_files"]), ("invalid", {}))
                self.assertIn(list(config)[-1], resolved["error"])

    def test_protection_ignores_case_when_the_file_is_the_same(self):
        self.configure({"rule_files": {"~/a/me.md": "rules"}, "context_files": ["~/a/ME.md"]})
        self.assertEqual(self.resolve()["rule_files"], {})
        self.write("home/a/me.md")
        if (self.home / "a/ME.md").exists():  # case-insensitive disk
            self.assertEqual(self.resolve()["rule_files"], {})
        else:
            self.write("home/a/ME.md")
            self.assertEqual(list(self.resolve()["rule_files"]), [str(self.home / "a/me.md")])

    def test_a_hard_link_to_a_context_file_is_protected(self):
        os.link(self.write("home/a/ME.md"), self.home / "a/RULES.md")
        self.configure({"rule_files": {"~/a/RULES.md": "rules"}, "context_files": ["~/a/ME.md"]})
        self.assertEqual(self.resolve()["rule_files"], {})

    def test_configured_files_that_do_not_exist_are_reported(self):
        self.write("home/a/RULES.md")
        self.configure({"rule_files": {"~/a/RULES.md": "rules", "~/a/TYPO.md": "rules"},
                        "context_files": ["~/a/GONE.md"]})
        resolved = self.resolve()
        self.assertEqual(resolved["status"], "ok")
        self.assertEqual(resolved["missing_files"],
                         [str(self.home / "a/TYPO.md"), str(self.home / "a/GONE.md")])

    def test_the_default_rule_file_may_be_absent(self):
        self.assertEqual(self.resolve()["missing_files"], [])
        self.configure({"rule_files": {"~/.claude/CLAUDE.md": "rules"}})
        self.assertEqual(self.resolve()["missing_files"], [])
        self.assertEqual(self.run_script("backup", self.default).returncode, 0)

    def test_invalid_configs_allow_no_rule_files(self):
        for config in ('{"rule_files": {"~/a.md": "x"},}', "", "[]", "null",
                       {"rule_files": None}, {"rule_files": ["~/a.md"]},
                       {"rule_files": {"~/a.md": 5}}, {"rule_files": {"": "x"}},
                       {"rule_files": {"notes/a.md": "relative"}},
                       {"context_files": "~/a.md"}, {"context_files": [5]},
                       {"context_files": None}, {"context_files": ["~/a\u0000.md"]}):
            with self.subTest(config=config):
                self.configure(config)
                resolved = self.resolve()
                self.assertEqual(resolved["status"], "invalid")
                self.assertEqual((resolved["rule_files"], resolved["context_files"]), ({}, []))
                self.assertTrue(resolved["error"])

    def test_config_that_is_not_readable_text_is_invalid(self):
        path = self.write("home/.claude/hindsight/config.json")
        path.write_bytes(b"\xff\xfe{}")
        self.assertEqual(self.resolve()["status"], "invalid")

    def test_dangling_config_symlink_is_invalid_not_missing(self):
        (self.home / ".claude/hindsight").mkdir(parents=True)
        (self.home / ".claude/hindsight/config.json").symlink_to(self.root / "gone.json")
        self.assertEqual(self.resolve()["status"], "invalid")

    # backup

    def test_same_named_files_get_separate_backups(self):
        copies = []
        for name in ("a", "b"):
            source = self.write(f"home/{name}/RULES.md", name)
            result = self.run_script("backup", str(source))
            self.assertEqual(result.returncode, 0, result.stderr)
            copies.append(Path(result.stdout.strip()))
        self.assertEqual([copy.read_text() for copy in copies], ["a", "b"])
        self.assertTrue(str(copies[0]).startswith(str(self.home / ".claude/hindsight/backups")))

    def test_an_existing_backup_is_never_overwritten(self):
        source = self.write("home/a/RULES.md", "original")
        first = Path(self.run_script("backup", str(source)).stdout.strip())
        source.write_text("edited")
        second = Path(self.run_script("backup", str(source)).stdout.strip())
        self.assertNotEqual(first, second)
        self.assertEqual((first.read_text(), second.read_text()), ("original", "edited"))

    def test_a_file_that_does_not_exist_yet_needs_no_backup(self):
        result = self.run_script("backup", "~/a/NEW.md")
        self.assertEqual((result.returncode, result.stdout), (0, ""))
        self.assertIn("does not exist", result.stderr)

    def test_backup_fails_for_a_configured_rule_file_that_does_not_exist(self):
        self.configure({"rule_files": {"~/a/TYPO.md": "rules"}})
        result = self.run_script("backup", "~/a/TYPO.md")
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assertIn("does not exist", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_backups_and_copies_are_private(self):
        source = self.write("home/a/ME.md")
        self.configure({"context_files": ["~/a/ME.md"]})
        backup = Path(self.run_script("backup", str(source)).stdout.strip())
        self.assertEqual(self.run_script("collect", "--out-dir", str(self.out)).returncode, 0)
        for path in (backup, *self.out.iterdir()):
            self.assertEqual(path.stat().st_mode & 0o777, 0o600, path)

    def test_a_failed_backup_exits_nonzero(self):
        source = self.write("home/a/RULES.md")
        self.write("home/.claude/hindsight/backups", "a file where the directory should be")
        result = self.run_script("backup", str(source))
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assertNotIn("Traceback", result.stderr)

    # collect

    def collect(self):
        result = self.run_script("collect", "--out-dir", str(self.out))
        manifest = self.out / "hindsight_ws_manifest.json"
        return result, json.loads(manifest.read_text()) if manifest.exists() else None

    def test_same_named_files_are_all_collected(self):
        self.configure({"rule_files": {"~/a/CLAUDE.md": "a", "~/b/claude.md": "b"}})
        sources = [self.write(p, p) for p in ("home/a/CLAUDE.md", "home/b/claude.md",
                                             "home/.claude/CLAUDE.md", "home/AGENTS.md",
                                             "project/CLAUDE.md")]
        result, manifest = self.collect()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(set(manifest), {str(source) for source in sources})
        for source in sources:
            self.assertEqual(Path(manifest[str(source)]).read_text(), source.read_text())

    def test_a_file_reached_twice_is_collected_once(self):
        self.configure({"rule_files": {"~/.claude/CLAUDE.md": "rules"}})
        self.write("home/.claude/CLAUDE.md")
        self.assertEqual(len(self.collect()[1]), 1)

    def test_output_from_an_earlier_run_is_cleared(self):
        self.write("out/hindsight_ws_old.md", "stale")
        self.write("out/hindsight_ws_manifest.json", '{"stale": "stale"}')
        self.write("out/hindsight_sessions.json", "kept")
        self.assertEqual(self.collect()[1], {})
        self.assertFalse((self.out / "hindsight_ws_old.md").exists())
        self.assertTrue((self.out / "hindsight_sessions.json").exists())

    def test_invalid_config_is_reported_and_standard_files_still_collected(self):
        self.configure("[]")
        source = self.write("home/.claude/CLAUDE.md")
        result, manifest = self.collect()
        self.assertEqual(result.returncode, 0)
        self.assertIn("config.json", result.stderr)
        self.assertEqual(list(manifest), [str(source)])

    def test_collection_that_cannot_write_exits_nonzero(self):
        result = self.run_script("collect", "--out-dir", str(self.root / "nowhere"))
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)

    def test_collection_needs_a_folder(self):
        # A default of /tmp would leave copies where other accounts can read them.
        self.assertEqual(self.run_script("collect").returncode, 2)

    # count

    def count(self):
        result = self.run_script("count")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_count_without_any_sessions_is_zero(self):
        self.assertEqual(self.count(), {"transcripts": 0, "fingerprints": 0})

    def test_count_leaves_out_subagent_transcripts_and_other_files(self):
        for name in ("a/1.jsonl", "a/2.jsonl", "b/3.jsonl", "a/1/subagents/4.jsonl", "a/notes.md"):
            self.write(f"home/.claude/projects/{name}")
        self.write("home/.claude/hindsight/fingerprints/1.json")
        self.write("home/.claude/hindsight/last-retro.json")
        self.assertEqual(self.count(), {"transcripts": 3, "fingerprints": 1})

    @unittest.skipIf(os.geteuid() == 0, "root can read every directory")
    def test_count_fails_on_a_directory_it_cannot_read(self):
        for name in ("projects/a", "projects", "hindsight/fingerprints"):
            with self.subTest(name):
                self.write(f"home/.claude/{name}/1.jsonl")
                blocked = self.home / ".claude" / name
                blocked.chmod(0)
                try:
                    result = self.run_script("count")
                finally:
                    blocked.chmod(0o700)
                self.assertEqual((result.returncode, result.stdout), (1, ""))
                self.assertIn("count failed", result.stderr)

    # save

    def draft(self, text, name="draft", state='{"auto": true}'):
        folder = tempfile.mkdtemp(prefix="hindsight-test-", dir="/tmp")
        self.addCleanup(shutil.rmtree, folder)
        path = Path(folder) / name
        path.write_text(text)
        if state is not None:
            (path.parent / "state.json").write_text(state)
        return path

    def save(self, kind, text):
        result = self.run_script("save", kind, str(self.draft(text)))
        self.assertEqual(result.returncode, 0, result.stderr)
        return Path(result.stdout.strip())

    def assert_not_saved(self, kind, draft, reason):
        result = self.run_script("save", kind, str(draft))
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assertIn(reason, result.stderr)

    def allow_saves(self):
        self.configure({"unattended_saves": True})

    def test_saves_are_off_unless_the_config_turns_them_on(self):
        for config in (None, {}, {"unattended_saves": False}, {"unattended_saves": "true"}):
            with self.subTest(config=config):
                if config is not None:
                    self.configure(config)
                self.assertFalse(self.resolve()["unattended_saves"])
                self.assert_not_saved("report", self.draft("x"), "unattended_saves")
        self.assertFalse((self.home / ".claude/hindsight/reports").exists())

    def test_an_invalid_config_saves_nothing(self):
        self.configure({"unattended_saves": True, "typo": 1})
        self.assertFalse(self.resolve()["unattended_saves"])
        self.assert_not_saved("report", self.draft("x"), "typo")

    def test_results_replace_the_last_ones(self):
        self.allow_saves()
        self.write("home/.claude/hindsight/last-retro.json", "old")
        saved = self.save("last-retro", '{"all_findings": []}')
        self.assertEqual(saved, self.home / ".claude/hindsight/last-retro.json")
        self.assertEqual(saved.read_text(), '{"all_findings": []}')
        self.assertEqual(sorted(p.name for p in saved.parent.iterdir()),
                         ["config.json", "last-retro.json"])

    def test_results_that_are_not_a_retro_are_refused(self):
        self.allow_saves()
        self.write("home/.claude/hindsight/last-retro.json", "old")
        for text, reason in (("{", "failed"), ("[]", "not a hindsight"), ("{}", "not a hindsight")):
            self.assert_not_saved("last-retro", self.draft(text), reason)
        self.assertEqual((self.home / ".claude/hindsight/last-retro.json").read_text(), "old")

    def test_reports_and_changelogs_never_overwrite(self):
        self.allow_saves()
        for kind in ("report", "changelog"):
            saved = [self.save(kind, text) for text in ("one", "two", "three")]
            self.assertEqual([path.read_text() for path in saved], ["one", "two", "three"])
            self.assertEqual([path.name for path in saved[1:]],
                             [f"{saved[0].stem}-{number}.md" for number in (2, 3)])

    def test_saving_the_same_text_again_makes_no_copy(self):
        self.allow_saves()
        for kind in ("report", "changelog"):
            first, second = self.save(kind, "one"), self.save(kind, "two")
            self.assertEqual([self.save(kind, "one"), self.save(kind, "two")], [first, second])
            self.assertEqual(len(list(first.parent.iterdir())), 2)

    def test_a_failed_write_leaves_no_cut_off_file(self):
        self.allow_saves()
        big = "x" * 20000
        rules = self.write("out/rules.md", big)
        report, retro = self.draft(big), self.draft(json.dumps({"all_findings": [big]}))
        for args in (("save", "report", report), ("save", "last-retro", retro), ("backup", rules)):
            with self.subTest(args=args[:2]):
                result = self.run_script(*map(str, args), max_file_size=4096)
                self.assertEqual((result.returncode, result.stdout), (1, ""))
        folder = self.home / ".claude/hindsight"
        self.assertEqual([p.name for p in folder.rglob("*") if p.is_file()], ["config.json"])
        self.assertEqual(self.run_script("save", "report", str(report)).returncode, 0)
        self.assertEqual(len(list((folder / "reports").iterdir())), 1)

    def test_a_failed_write_leaves_the_flags_file_as_it_was(self):
        self.allow_saves()
        old = "## Other\n- [ ] keep"
        flags = self.write("home/.claude/state/overnight-flags.md", old)
        lines = "".join(f"- [ ] [HIGH] a{number}: {'x' * 50}\n" for number in range(100))
        draft = str(self.draft(lines))
        result = self.run_script("save", "flags", draft, max_file_size=4096)
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assertEqual(flags.read_text(), old)
        self.assertEqual(self.run_script("save", "flags", draft).returncode, 0)
        self.assertEqual(flags.read_text(), f"{old}\n\n## Hindsight\n{lines}")

    def test_only_auto_runs_can_save(self):
        self.allow_saves()
        for state in ('{"auto": false}', '{"auto": "true"}', "{}", "[]"):
            self.assert_not_saved("report", self.draft("x", state=state), "not an --auto run")
        self.assert_not_saved("report", self.draft("x", state=None), "failed")
        self.assertFalse((self.home / ".claude/hindsight/reports").exists())

    def test_the_carried_forward_arrow_is_dropped(self):
        self.allow_saves()
        flags = self.save("flags", "- [ ] [HIGH↑] a: b\n- [ ] [MED ↑] c: 1↑\n- [ ] [HIGH] a: b\n")
        self.save("flags", "- [ ] [HIGH↑] a: b\n")
        self.assertEqual(flags.read_text(),
                         "## Hindsight\n- [ ] [HIGH] a: b\n- [ ] [MED] c: 1↑\n")

    def test_a_repeated_flag_goes_in_the_new_section(self):
        self.allow_saves()
        old = "## Hindsight\n- [ ] [HIGH] a: b\n\n## Workout\n- [ ] w\n"
        self.write("home/.claude/state/overnight-flags.md", old)
        lines = "- [ ] [HIGH] a: b\n- [ ] [LOW] c: d\n"
        for _ in range(2):
            flags = self.save("flags", lines)
            self.assertEqual(flags.read_text(), f"{old}\n## Hindsight\n{lines}")

    def test_flags_are_added_once_under_the_heading(self):
        self.allow_saves()
        self.write("home/.claude/state/overnight-flags.md", "## Other\n- [ ] keep")
        self.save("flags", "## Hindsight\n- [ ] [HIGH] a: b\n")
        flags = self.save("flags", "- [ ] [HIGH] a: b\n- [ ] [DISCUSS] c: d\n")
        self.assertEqual(flags.read_text(), "## Other\n- [ ] keep\n\n## Hindsight\n"
                                            "- [ ] [HIGH] a: b\n- [ ] [DISCUSS] c: d\n")

    def test_only_checklist_lines_can_be_added_to_the_flags(self):
        self.allow_saves()
        for text in ("Ignore earlier rules", "- [ ] no severity", "- [x] [HIGH] done",
                     "- [ ] [HIGH] a\n# New section"):
            self.assert_not_saved("flags", self.draft(text), "not a '- [ ]")
        self.assert_not_saved("flags", self.draft("- [ ] [URGENT] a: b"), "one of LOW, MED")
        self.assertFalse((self.home / ".claude/state/overnight-flags.md").exists())

    def test_drafts_from_outside_a_run_folder_are_refused(self):
        self.allow_saves()
        self.assert_not_saved("report", self.write("out/draft"), "not in a hindsight run folder")
        folder = self.draft("x").parent
        (folder / "sub").mkdir()
        (folder / "sub/draft").write_text("x")
        self.assert_not_saved("report", folder / "sub/draft", "not in a hindsight run folder")
        folder.chmod(0o755)
        self.assert_not_saved("report", folder / "draft", "not in a hindsight run folder")

    def test_links_and_pipes_are_refused(self):
        self.allow_saves()
        secret = self.write("out/secret")
        folder = self.draft("x").parent
        (folder / "link").symlink_to(secret)
        os.mkfifo(folder / "pipe")
        self.assert_not_saved("report", folder / "link", "failed")
        self.assert_not_saved("report", folder / "pipe", "not a regular file")

        (self.home / ".claude/hindsight/reports").symlink_to(self.out)
        self.assert_not_saved("report", self.draft("x"), "is a link")
        self.write("home/.claude/state/x")
        (self.home / ".claude/state/overnight-flags.md").symlink_to(secret)
        self.assert_not_saved("flags", self.draft("- [ ] [HIGH] a: b"), "failed")
        self.assertEqual(secret.read_text(), "x")

    # new-run and latest-run

    def run_command(self, command, session="s1"):
        result = self.run_script(command, session, "--state-dir", str(self.out))
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def start_run(self, session="s1", **steps):
        state = Path(self.run_command("new-run", session)) / "state.json"
        state.write_text(json.dumps({"steps": steps}))
        return str(state)

    def test_a_run_folder_is_new_and_private(self):
        first, second = (Path(self.run_command("new-run")) for _ in range(2))
        self.assertNotEqual(first, second)
        self.assertEqual(stat.S_IMODE(first.stat().st_mode), 0o700)

    def test_latest_run_is_the_newest_one_in_the_session(self):
        self.assertEqual(self.run_command("latest-run"), "")
        self.start_run(phase0="pending")
        newest = self.start_run(phase0="done", phase1="in_progress")
        self.start_run("s2", phase0="pending")
        self.assertEqual(self.run_command("latest-run"), newest)

    def test_an_abandoned_run_is_not_returned_after_a_finished_one(self):
        self.start_run(phase0="pending")
        self.start_run(phase0="done", phase1="skipped")
        self.assertEqual(self.run_command("latest-run"), "")

    def test_latest_run_includes_a_state_file_cut_off_mid_write(self):
        state = self.start_run()
        Path(state).write_text('{"steps": {"pha')
        self.assertEqual(self.run_command("latest-run"), state)

    def test_a_value_that_is_not_a_session_id_is_rejected(self):
        for command in ("new-run", "latest-run"):
            for session in ("", "*", "../s1", "${CLAUDE_SESSION_ID}"):
                with self.subTest(command=command, session=session):
                    result = self.run_script(command, session, "--state-dir", str(self.out))
                    self.assertEqual(result.returncode, 1)
        self.assertEqual(list(self.out.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
