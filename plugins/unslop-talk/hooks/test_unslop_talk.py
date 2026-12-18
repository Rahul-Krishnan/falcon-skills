#!/usr/bin/env python3
"""Tests for unslop_talk.py. Runs the hooks as subprocesses, the way Claude Code does.

Usage: python3 plugins/unslop-talk/hooks/test_unslop_talk.py
"""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HOOK = Path(__file__).parent / "unslop_talk.py"
PATTERNS = Path(__file__).parent / "patterns.json"
sys.path.insert(0, str(HOOK.parent))
import unslop_talk  # noqa: E402

# The tests that call the module directly must not see the user's own list either.
os.environ.pop("UNSLOP_TALK_PATTERNS", None)
unslop_talk.USER_PATTERNS = PATTERNS

# Without the user's own settings, which would change what the tests see.
BASE_ENV = {name: value for name, value in os.environ.items() if not name.startswith("UNSLOP_TALK_")}

CLEAN = (
    "The cache key now includes the tenant id, which is why the earlier lookups collided. "
    "I changed the key builder and added a regression test for two tenants sharing a user id."
)
SLOPPY = (
    "Great question! Let me delve into the caching layer \u2014 it plays a crucial role in the "
    "request path, and the lookups collide because the key leaves out the tenant id."
)


class UnslopTalkTest(unittest.TestCase):
    def setUp(self):
        # A private TMPDIR isolates throttle and pickup files. A private HOME keeps a
        # personal ~/.claude/unslop-talk-patterns.json on this machine out of the results.
        self.tmp = tempfile.mkdtemp()
        self.home = tempfile.mkdtemp()

    def folder(self):
        return Path(self.tmp, f"claude-unslop-talk-{os.getuid() if hasattr(os, 'getuid') else None}")

    def session_file(self, kind):
        """The hook's own path for a file, with its folder in place."""
        self.folder().mkdir(mode=0o700, exist_ok=True)
        return self.folder() / f"{kind}-s1"

    def run_hook(self, mode, payload, env=None):
        if isinstance(payload, dict):
            payload = json.dumps({"session_id": "s1", **payload}, ensure_ascii=False)
        result = subprocess.run(
            [sys.executable, str(HOOK), mode], input=payload.encode(), capture_output=True,
            env={**BASE_ENV, "TMPDIR": self.tmp, "HOME": self.home, **(env or {})},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        return result.stdout.decode()

    def detect(self, reply, **kwargs):
        self.assertEqual(self.run_hook("detect", {"last_assistant_message": reply}, **kwargs), "")

    def inject(self, **kwargs):
        """Return the note handed to Claude on the next prompt, or '' when there is none."""
        stdout = self.run_hook("inject", {}, **kwargs)
        if not stdout.strip():
            return ""
        output = json.loads(stdout)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "UserPromptSubmit")
        return output["additionalContext"]

    def note_for(self, reply, **kwargs):
        self.detect(reply, **kwargs)
        return self.inject(**kwargs)

    def assert_flags(self, name, flagged, clean):
        """Check which texts trip the bundled pattern with this name."""
        for text, expected in [(text, True) for text in flagged] + [(text, False) for text in clean]:
            with self.subTest(text=text):
                self.assertEqual(any(name in line for line in unslop_talk.find_violations(text)), expected)

    def test_clean_reply_leaves_no_note(self):
        self.assertEqual(self.note_for(CLEAN), "")

    def test_sloppy_reply_is_reported_on_the_next_prompt(self):
        note = self.note_for(SLOPPY)
        self.assertIn("UNSLOP-TALK", note)
        for name in ("Em dash or double hyphen", "Sycophantic / servile opener",
                     "Overused AI vocabulary", "Significance / legacy inflation"):
            self.assertIn(name, note)
        self.assertRegex(note, r"(?m)^1\. ")
        self.assertIn("Respond directly; skip the flattery.", note)

    def test_note_is_delivered_once(self):
        self.assertTrue(self.note_for(SLOPPY))
        self.assertEqual(self.inject(), "")

    def test_text_inside_code_is_never_flagged(self):
        reply = (
            "The fixture below is the string the parser has to accept, quoted exactly as the upstream "
            "service sends it.\n\n```\nGreat question \u2014 let me delve into it\n```\n\n"
            "Inline it is `a testament to` the old format, and the parser handles both forms."
        )
        self.assertEqual(self.note_for(reply), "")

    def test_tilde_fences_and_quoted_lines_are_never_flagged(self):
        intro = "The parser accepts the older format, and this is exactly what it receives from upstream."
        for block in ("~~~\nLet me delve into it \u2014 now\n~~~", "> Let me delve into it \u2014 now"):
            with self.subTest(block=block):
                self.assertEqual(self.note_for(f"{intro}\n\n{block}\n\nThe tests pass.", env={"TMPDIR": tempfile.mkdtemp()}), "")

    def test_text_after_a_block_is_still_checked(self):
        reply = "The parser accepts the older format, shown here.\n\n~~~\nx = 1\n~~~\n\nLet me delve into why that matters."
        self.assertIn("Overused AI vocabulary", self.note_for(reply))

    def test_a_reply_ending_in_a_block_has_no_mic_drop(self):
        intro = "The parser accepts the older format.\n\nThat was the whole story."
        for block in ("```\nnever trust the old cache.\n```", "~~~\nnever trust the old cache.\n~~~",
                      "> never trust the old cache."):
            with self.subTest(block=block):
                self.assertEqual(self.note_for(f"{intro}\n\n{block}", env={"TMPDIR": tempfile.mkdtemp()}), "")

    def test_staccato_run_is_flagged(self):
        reply = ("The migration ran on the staging database overnight without any errors reported. "
                 "It was fast. It was clean. It was safe. The production run is scheduled for Thursday.")
        self.assertIn("Staccato fragments", self.note_for(reply))

    def test_mic_drop_closer_is_flagged(self):
        reply = ("The retry loop had no backoff, so every failure doubled the load on the service it was "
                 "waiting for.\n\nThat was the whole story.")
        self.assertIn("Mic-drop", self.note_for(reply))

    def test_short_status_closer_is_not_a_mic_drop(self):
        reply = ("The retry loop had no backoff, so every failure doubled the load on the service it was "
                 "waiting for. I added exponential backoff with jitter.\n\nAll the tests pass.")
        self.assertEqual(self.note_for(reply), "")

    def test_mic_drop_needs_a_stock_dramatic_line(self):
        self.assert_flags("Mic-drop", [
            "It retried forever. That was the whole story.", "It shipped.\n\nAnd that changes everything.",
            "It shipped. That was\nthe whole story.", "That\u2019s the point.", "Nothing else matters.",
        ], [
            "I pushed the branch.", "The PR is open.", "No regressions found.", "I am watching the folder.",
            "The setting lives in `settings.json`.", "That is `settings.json`.", "This is ready.",
            "Nothing was deleted.", "This is intentional.", "It is disabled by default.",
            "I read the whole story.", "I kept the reason\nthat was given.", "I asked whether\nthat was the point.",
        ])

    def test_a_reply_ending_in_structure_has_no_mic_drop(self):
        closer = "That was the whole story."
        self.assert_flags("Mic-drop", [f"- first\n- second\n\n{closer}"], [
            f"{closer}\n\n- first\n- second", f"1. Keep it.\n2. {closer}", f"# {closer}", f"| {closer} |",
            f"* {closer}", f"+ {closer}",
        ])

    def test_staccato_runs_stop_at_breaks_code_and_status(self):
        run = "It was fast. It was small. It was safe."
        self.assert_flags("Staccato", [run, f"# Title\n{run}", f"First.\n\n{run}"], [
            "Install the package.\n\n```\nx\n```\n\nStart the server.\n\n```\ny\n```\n\nCheck the logs.",
            "It was fast.\n\nIt was small.\n\nIt was safe.",
            "It was fast.\n# Next\nIt was small. It was safe.",
            "Run `git fetch origin main` first. Use `git rebase main` then. Then try `make lint` again.",
            "Tests pass. Lint is clean. PR is open.",
            "Both suites passed. Typecheck succeeded. Nothing else failed.",
            "1. It was fast.\n2. It was small.\n3. It was safe.",
        ])

    def test_code_is_matched_by_delimiter_length(self):
        self.assert_flags("AI vocabulary", [
            "``a ` b`` and then delve into it", "a stray ` here\n\nthen delve into it, `x`",
            "````\n```\n````\ndelve into it",
        ], [
            "``a ` b`` then `delve into` it", "````\n```\ndelve into it\n```\ndelve\n````",
            "~~~\n```\ndelve\n~~~", "```\ndelve into an unclosed fence", "  ```py\n  delve\n  ```",
        ])

    def test_a_fence_can_open_on_a_list_item(self):
        self.assert_flags("AI vocabulary", ["- ```\n  x\n  ```\nthen delve in", "1. ~~~\n   x\n   ~~~\nthen delve in"], [
            "- ```bash\n  delve\n  ```\nok", "1. ```bash\n   delve\n   ```\nok", "- 2) ~~~\n  delve\n  ~~~\nok",
        ])

    def test_negative_parallelism_skips_plain_status(self):
        self.assert_flags("negative parallelism", [
            "Not a bug. It's a feature here", "It's not the cache. It's the key",
            "It's not about speed. It's about trust", "Not just fast. It's reliable too",
        ], ["Not yet. It's still running on the branch", "It's not running. It's disabled by the flag"])

    def test_sycophantic_openers(self):
        self.assert_flags("Sycophantic", [
            "Great question, here it is", "You're absolutely right", "Excellent point about it",
            "I'd be happy to look", "Happy to help with it", "Certainly! Here is the fix.",
            "Of course! Here it is.", "Absolutely! Here it is.",
        ], ["It is certainly fixed.", "It will of course fail."])

    def test_ing_openers_in_any_paragraph(self):
        self.assert_flags("Superficial -ing", [
            "Highlighting the gains, we ship.", "It works.  Highlighting the gains, we ship.",
            "It works:\n\nHighlighting the gains, we ship.",
        ], ["We are Highlighting it."])

    def test_ai_vocabulary_word_forms(self):
        self.assert_flags("AI vocabulary", [
            "delve in", "it delves in", "we delved in", "delving in", "this underscores the need",
        ], ["use a leading underscore", "two underscores in a name", "an underscored name"])

    def test_table_separators_are_not_double_hyphens(self):
        self.assert_flags("Em dash", ["this -- that", "| a -- b |"], ["| a | b |\n| -- | :-- |\n| c | d |"])

    def test_short_replies_are_ignored(self):
        self.assertEqual(self.note_for("Great question! Done \u2014 ok."), "")

    def test_notes_are_throttled_per_session(self):
        self.assertTrue(self.note_for(SLOPPY))
        self.assertEqual(self.note_for(SLOPPY), "")
        self.assertTrue(self.note_for(SLOPPY, env={"UNSLOP_TALK_THROTTLE": "0"}))

    def test_a_throttle_that_is_not_a_finite_number_means_the_default(self):
        for value in ("5m", "nan", "inf"):
            with self.subTest(value=value):
                env = {"UNSLOP_TALK_THROTTLE": value, "TMPDIR": tempfile.mkdtemp()}
                self.assertTrue(self.note_for(SLOPPY, env=env))
                self.assertEqual(self.note_for(SLOPPY, env=env), "")

    def test_a_throttle_time_in_the_future_is_ignored(self):
        self.session_file("throttle").write_text(str(time.time() + 86400))
        self.assertTrue(self.note_for(SLOPPY))

    def test_no_note_when_the_throttle_cannot_be_written(self):
        self.session_file("throttle").mkdir()
        self.assertEqual(self.note_for(SLOPPY), "")

    def test_a_newer_reply_replaces_an_undelivered_note(self):
        for reply, expected in ((CLEAN, ""), ("Done.", ""), (f"{CLEAN} Moreover \u2014 yes.", "Em dash")):
            with self.subTest(reply=reply):
                env = {"TMPDIR": tempfile.mkdtemp()}
                self.detect(SLOPPY, env=env)
                note = self.note_for(reply, env=env)
                self.assertIn(expected, note)
                self.assertEqual(bool(note), bool(expected))
                self.assertNotIn("Sycophantic", note)

    def test_an_undelivered_note_does_not_use_up_the_throttle(self):
        self.detect(SLOPPY)
        self.detect(CLEAN)
        self.assertTrue(self.note_for(SLOPPY))
        self.assertEqual(self.note_for(SLOPPY), "")

    @unittest.skipUnless(hasattr(os, "getuid"), "needs POSIX file owners")
    def test_a_folder_of_another_user_is_not_used(self):
        # The hook runs with a made-up user id, so the folder it finds belongs to someone else.
        uid = os.getuid() + 1
        folder = Path(self.tmp, f"claude-unslop-talk-{uid}")
        folder.mkdir()
        Path(folder, "pickup-s1").write_text("planted")
        for mode in ("inject", "detect"):
            with self.subTest(mode=mode):
                code = (f"import os, runpy, sys; os.getuid = lambda: {uid}; sys.argv = ['x', {mode!r}]; "
                        f"runpy.run_path({str(HOOK)!r}, run_name='__main__')")
                payload = json.dumps({"session_id": "s1", "last_assistant_message": SLOPPY})
                result = subprocess.run([sys.executable, "-c", code], input=payload.encode(), capture_output=True,
                                        env={**BASE_ENV, "TMPDIR": self.tmp, "HOME": self.home})
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))
                self.assertEqual([path.name for path in folder.iterdir()], ["pickup-s1"])
                self.assertEqual(Path(folder, "pickup-s1").read_text(), "planted")

    @unittest.skipUnless(hasattr(os, "getuid"), "needs POSIX links")
    def test_a_link_in_place_of_the_folder_is_not_used(self):
        target = Path(self.tmp, "target")
        target.write_text("mine")
        os.link(target, self.folder())
        self.assertEqual(self.note_for(SLOPPY), "")
        self.assertEqual(target.read_text(), "mine")
        self.folder().unlink()
        elsewhere = Path(tempfile.mkdtemp())
        self.folder().symlink_to(elsewhere)
        self.assertEqual(self.note_for(SLOPPY), "")
        self.assertEqual(list(elsewhere.iterdir()), [])

    @unittest.skipUnless(hasattr(os, "getuid"), "needs POSIX permissions")
    def test_session_files_are_kept_in_a_private_folder(self):
        self.detect(SLOPPY)
        self.assertEqual(self.folder().stat().st_mode & 0o777, 0o700)
        self.assertEqual({path.name for path in self.folder().iterdir()}, {"pickup-s1", "throttle-s1"})
        self.assertEqual([path.name for path in Path(self.tmp).iterdir()], [self.folder().name])

    @unittest.skipUnless(hasattr(os, "getuid"), "needs the POSIX account database")
    def test_no_home_directory_means_the_bundled_list(self):
        code = ("import pwd, runpy, sys\ndef missing(*_): raise KeyError\npwd.getpwuid = missing\n"
                f"sys.argv = ['x', 'detect']; runpy.run_path({str(HOOK)!r}, run_name='__main__')")
        env = {name: value for name, value in BASE_ENV.items() if name != "HOME"}
        payload = json.dumps({"session_id": "s1", "last_assistant_message": SLOPPY})
        result = subprocess.run([sys.executable, "-c", code], input=payload.encode(), capture_output=True,
                                env={**env, "TMPDIR": self.tmp})
        self.assertEqual((result.returncode, result.stderr), (0, b""))
        self.assertIn("Em dash", self.inject())

    def test_input_is_read_as_utf8_whatever_the_locale(self):
        reply = "The parser accepts the older format, and it works \u2014 mostly, on every field."
        self.assertIn("Em dash", self.note_for(reply, env={"PYTHONIOENCODING": "cp1252"}))

    def test_custom_pattern_file_replaces_the_bundled_list(self):
        custom = Path(self.tmp) / "mine.json"
        custom.write_text(json.dumps({"patterns": [
            {"name": "Says moreover", "regex": r"\bmoreover\b", "flags": "i"},
        ]}))
        env = {"UNSLOP_TALK_PATTERNS": str(custom), "UNSLOP_TALK_THROTTLE": "0"}
        self.assertIn("Says moreover", self.note_for(
            "Moreover, the cache key now includes the tenant id, which stops the collisions.", env=env))
        self.assertEqual(self.note_for(
            "Great question! The cache key now includes the tenant id, which stops the collisions.", env=env), "")

    def test_home_pattern_file_is_used_when_present(self):
        target = Path(self.home) / ".claude" / "unslop-talk-patterns.json"
        target.parent.mkdir(parents=True)
        target.write_text(json.dumps({"patterns": [{"name": "Says furthermore", "regex": "furthermore", "flags": "i"}]}))
        self.assertIn("Says furthermore", self.note_for(
            "Furthermore, the cache key now includes the tenant id, which stops the collisions."))

    def test_unreadable_custom_file_falls_back_to_the_bundled_list(self):
        broken = Path(self.tmp) / "broken.json"
        broken.write_text("{not json")
        for path in (str(broken), "~nosuchuser/patterns.json"):
            with self.subTest(path=path):
                env = {"UNSLOP_TALK_PATTERNS": path, "TMPDIR": tempfile.mkdtemp()}
                self.assertIn("Em dash", self.note_for(SLOPPY, env=env))

    def test_one_bad_regex_does_not_disable_the_rest(self):
        custom = Path(self.tmp) / "mixed.json"
        custom.write_text(json.dumps({"patterns": [
            {"name": "Broken", "regex": "(unclosed", "flags": ""},
            {"name": "Broken too", "regex": "a{99999999999999}"},
            {"name": "Says delve", "regex": "delve", "flags": "i"},
        ]}))
        note = self.note_for(SLOPPY, env={"UNSLOP_TALK_PATTERNS": str(custom)})
        self.assertIn("Says delve", note)
        self.assertNotIn("Broken", note)

    def test_wrong_types_in_a_custom_file(self):
        custom = Path(self.tmp) / "types.json"
        delve = {"name": "Says delve", "regex": "delve"}
        for patterns, expected in [
            (None, "Em dash"), ("text", "Em dash"), ({}, "Em dash"), ([7, None], "Em dash"),
            ([{"name": "x", "regex": 5}, {"check": []}, {"check": "nope"}, {"name": "x"}, delve], "Says delve"),
        ]:
            with self.subTest(patterns=patterns):
                custom.write_text(json.dumps({"patterns": patterns}))
                env = {"UNSLOP_TALK_PATTERNS": str(custom), "TMPDIR": tempfile.mkdtemp()}
                self.assertIn(expected, self.note_for(SLOPPY, env=env))

    def test_a_custom_file_can_leave_out_the_built_in_checks(self):
        custom = Path(self.tmp) / "checks.json"
        reply = "The retry loop had no backoff, so every failure doubled the load.\n\nThat was the whole story."
        for patterns, expected in [
            ([{"name": "Says delve", "regex": "delve"}], ""), ([{"name": "Closer", "check": "mic-drop"}], "Closer"),
        ]:
            with self.subTest(patterns=patterns):
                custom.write_text(json.dumps({"patterns": patterns}))
                note = self.note_for(reply, env={"UNSLOP_TALK_PATTERNS": str(custom)})
                self.assertIn(expected, note)
                self.assertEqual(bool(note), bool(expected))

    def test_malformed_input_exits_zero_and_silent(self):
        for mode in ("detect", "inject", "unknown-mode"):
            for payload in ("", "not json", "[1]", '{"last_assistant_message": 7}'):
                self.assertEqual(self.run_hook(mode, payload), "")

    def test_every_bundled_entry_loads_and_trips_on_its_own_example(self):
        entries = json.loads(PATTERNS.read_text(encoding="utf-8"))["patterns"]
        self.assertGreater(len(entries), 10)
        self.assertEqual(len({entry["id"] for entry in entries}), len(entries))
        for entry in entries:
            with self.subTest(pattern=entry["id"]):
                self.assertIn(f"{entry['name']}. {entry['fix']}", unslop_talk.find_violations(entry["example"]))


if __name__ == "__main__":
    unittest.main()
