#!/usr/bin/env python3
"""Regression tests for validate_structure.py.

Every case here is a defect the validator once had. The two that matter most are the
false negatives (a malformed plugin passing) and the crashes (a traceback in CI instead
of a violation report), because both fail silently in the direction of "looks fine".

Builds throwaway plugin trees in a temp dir and runs the real validator against them as
a subprocess, so this exercises the actual CI entry point rather than importing internals.

Stdlib only. Usage: python3 scripts/test_validate_structure.py
"""

import json
import subprocess
import sys
import tempfile
from copy import deepcopy
from pathlib import Path

VALIDATOR = Path(__file__).parent / "validate_structure.py"

GOOD_SKILL = """---
name: demo
description: "A demo skill."
user-invocable: true
allowed-tools: "Read, Write"
---

# Demo
"""
GOOD_PLUGIN = {
    "name": "demo",
    "description": "d",
    "version": "0.1.0",
    "author": {"name": "R"},
    "keywords": ["k"],
}
GOOD_EVAL = {
    "project": "demo",
    "skill_name": "demo",
    "test_cases": [{"id": "TC-1", "name": "n", "prompt": "p", "checks": ["c"]}],
    "dimensions": {
        "task_completion": 0.3,
        "invocation": 0.2,
        "efficiency": 0.2,
        "best_practices": 0.15,
        "business_impact": 0.15,
    },
}
GOOD_OUTCOME_EVAL = {
    "schema_version": 3,
    "measurement": "outcomes",
    "project": "demo",
    "skill_name": "demo",
    "test_cases": [{
        "id": "TC-1",
        "name": "Preserves the requested artifact",
        "prompt": "Improve the skill without changing its required output.",
        "mode": "execution",
        "checks": [{
            "id": "artifact-contract",
            "description": "The improved skill still produces the required artifact.",
            "method": "artifact",
            "required": True,
        }],
    }],
}
GOOD_MARKETPLACE = {
    "name": "m",
    "plugins": [{"name": "demo", "source": "./plugins/demo", "description": "d"}],
}

SKILL_DEEP_NESTING = """---
name: demo
description: "A demo skill."
user-invocable: true
metadata:
  some-other-block:
    allowed-tools: buried-three-levels-deep
---
"""
SKILL_TAB_INDENTED = (
    '---\nname: demo\ndescription: "A demo skill."\nmetadata:\n'
    '\tuser-invocable: true\n\tallowed-tools: "Read"\n---\n'
)
SKILL_TOOLS_AS_LIST = """---
name: demo
description: "A demo skill."
user-invocable: true
allowed-tools:
  - Read
  - Write
  - Bash
---
"""
# Same-indent sequence items are valid YAML too, and a following sibling key must still
# be read as a key rather than swallowed into the list.
SKILL_TOOLS_AS_FLAT_LIST = """---
name: demo
description: "A demo skill."
allowed-tools:
- Read
- Write
user-invocable: true
---
"""

# Claude Code reads these fields only at the top level and ignores them here.
SKILL_FIELDS_UNDER_METADATA = """---
name: demo
description: "A demo skill."
metadata:
  user-invocable: true
  argument-hint: "[file]"
  allowed-tools: "Read, Write"
---
"""


def skill_with_tools(tools):
    return GOOD_SKILL.replace('"Read, Write"', tools)


SKILL_TOP_LEVEL_NO_TOOLS = """---
name: demo
description: "A demo skill."
user-invocable: true
---
"""


# A hook-only plugin: no skills/ tree, just hooks/hooks.json and the files it runs.
GOOD_HOOKS = {
    "hooks": {
        "PostToolUse": [{
            "hooks": [{"type": "command", "command": 'bash "${CLAUDE_PLUGIN_ROOT}/hooks/tick.sh"'}],
        }],
    },
}
GOOD_HOOK_FILES = {"hooks/tick.sh": "#!/bin/bash\n", "hooks/test_tick.sh": "#!/bin/bash\n"}
GOOD_MODULE_HOOKS = {"modules": ["./register.ts"]}
GOOD_MODULE_FILES = {
    "hooks/register.ts": "export const register = () => {}\n",
    "hooks/register.test.ts": "// tests\n",
}


def command_hooks(command):
    """hooks.json with one PostToolUse command hook running `command`."""
    return {"hooks": {"PostToolUse": [{"hooks": [{"type": "command", "command": command}]}]}}


def event_hooks(entries):
    return {"hooks": {"PostToolUse": entries}}


def build_tree(root, skill=GOOD_SKILL, plugin=GOOD_PLUGIN, evals=GOOD_EVAL,
               marketplace=GOOD_MARKETPLACE, skill_bytes=None, evals_dir="evals",
               with_skill=True, hooks=None, hooks_text=None, hook_files=None, links=None):
    plugin_dir = root / "plugins" / "demo"
    (plugin_dir / ".claude-plugin").mkdir(parents=True)
    (root / ".claude-plugin").mkdir(parents=True)
    (plugin_dir / ".claude-plugin" / "plugin.json").write_text(json.dumps(plugin))
    (root / ".claude-plugin" / "marketplace.json").write_text(json.dumps(marketplace))

    if with_skill:
        skill_dir = plugin_dir / "skills" / "demo"
        (skill_dir / evals_dir).mkdir(parents=True)
        if skill_bytes is not None:
            (skill_dir / "SKILL.md").write_bytes(skill_bytes)
        else:
            (skill_dir / "SKILL.md").write_text(skill)
        (skill_dir / evals_dir / "eval_criteria.json").write_text(json.dumps(evals))

    if hooks is not None or hooks_text is not None:
        (plugin_dir / "hooks").mkdir(parents=True, exist_ok=True)
        (plugin_dir / "hooks" / "hooks.json").write_text(
            hooks_text if hooks_text is not None else json.dumps(hooks)
        )
    for relative, content in (hook_files or {}).items():
        target = plugin_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    for relative, destination in (links or {}).items():
        link = plugin_dir / relative
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(destination)
    return root


def hook_only(hooks=GOOD_HOOKS, hook_files=GOOD_HOOK_FILES, **kwargs):
    return {"with_skill": False, "hooks": hooks, "hook_files": hook_files, **kwargs}


def outcome_suite(case=None, **updates):
    suite = deepcopy(GOOD_OUTCOME_EVAL)
    if case:
        suite["test_cases"][0].update(case)
    suite.update(updates)
    return {"evals": suite}


SKILL_GRADER = '''---
type: tool_used
tool: Skill
input_match: '"skill"\\s*:\\s*"(?:[\\w-]+:)?demo"'
weight: 1.0
---
'''


def generated_case(grader=SKILL_GRADER, name="n", tags="", **case):
    """A suite in demo-evals/ with one case and the files generated for it."""
    files = {"skills/demo/evals/n/prompt.md": f'---\nname: "{name}"\n{tags}---\n\np\n'}
    if grader:
        files["skills/demo/evals/n/graders/00-loads-the-skill.md"] = grader
    evals = {**GOOD_EVAL, "test_cases": [{**GOOD_EVAL["test_cases"][0], **case}]}
    return {"evals": evals, "evals_dir": "demo-evals", "hook_files": files}


# (description, tree kwargs, expected outcome)
CASES = [
    ("a valid tree passes", {}, "pass"),

    # Published copies come from a live install, so paths from that machine leak in.
    ("SKILL.md names a file under the author's own project tree",
     {"skill": GOOD_SKILL + "\nRules live in `~/Projects/assistant/rules/RULES.md`.\n"},
     "fail", "machine-specific path"),
    ("an eval fixture carries an absolute macOS home path",
     {"evals": {**GOOD_EVAL, "project": "/Users/someone/.claude/skills/demo"}},
     "fail", "machine-specific path"),
    ("a macOS home with nothing after the user name",
     {"skill": GOOD_SKILL + "\nRun it from /Users/someone\n"}, "fail", "machine-specific path"),
    ("a project tree with no trailing slash",
     {"skill": GOOD_SKILL + "\nFirst `cd ~/Projects`.\n"}, "fail", "machine-specific path"),
    ("a project tree spelled with $HOME",
     {"skill": GOOD_SKILL + "\nRead $HOME/Projects/x.\n"}, "fail", "machine-specific path"),
    ("a project tree spelled with ${HOME}",
     {"skill": GOOD_SKILL + '\nRead "${HOME}/Projects/x".\n'}, "fail", "machine-specific path"),
    ("a directory that only starts with Projects passes",
     {"skill": GOOD_SKILL + "\nRead ~/ProjectsArchive/x and ~/Projects-old/x.\n"}, "pass"),
    ("a machine path in a script with no suffix",
     {"hook_files": {"skills/demo/scripts/run": "cd /Users/someone/x\n"}},
     "fail", "machine-specific path"),
    ("a machine path in a file with an unusual suffix",
     {"hook_files": {"skills/demo/notes.json.bak": "/Users/someone/x\n"}},
     "fail", "machine-specific path"),
    ("a machine path in a generated directory is ignored",
     {"hook_files": {"skills/demo/output/log.txt": "/Users/someone/x\n"}}, "pass"),
    ("paths under ~/.claude are portable and stay allowed",
     {"skill": GOOD_SKILL + "\nState lives in `~/.claude/demo/state.json`.\n"}, "pass"),

    # Generated cases must check that the skill was loaded, when there is a call to find.
    ("a generated case with the skill grader passes", generated_case(), "pass"),
    ("a generated case lost its skill grader", generated_case(grader=None), "fail", "no 'tool_used' grader"),
    ("the skill grader names another skill",
     generated_case(grader=SKILL_GRADER.replace("demo", "demo2")), "fail", "no 'tool_used' grader"),
    ("the skill grader matches any skill",
     generated_case(grader=SKILL_GRADER.replace('(?:[\\w-]+:)?demo"', '')), "fail", "no 'tool_used' grader"),
    ("the skill grader has a broken pattern",
     generated_case(grader=SKILL_GRADER.replace("(?:", "(").replace(")?", "")), "fail", "no 'tool_used' grader"),
    ("the skill grader looks at another tool",
     generated_case(grader=SKILL_GRADER.replace("tool: Skill", "tool: Read")), "fail", "no 'tool_used' grader"),
    ("a slash command case needs no skill grader", generated_case(grader=None, prompt="/demo x"), "pass"),
    ("a slash command case has a skill grader", generated_case(prompt="/demo x"), "fail", "always fails"),
    ("a case that doesn't target the skill needs no grader",
     generated_case(grader=None, target_skills=["other"]), "pass"),
    ("a generated case's tag matches its category",
     generated_case(category="execution", tags='tags: ["execution"]\n'), "pass"),
    ("a tag written as a YAML list item matches too",
     generated_case(category="execution", tags="tags:\n  - execution\n"), "pass"),
    ("a generated case has another category's tag",
     generated_case(category="execution", tags='tags: ["edge_case"]\n'), "fail", "tags must match"),
    ("a generated case has an extra tag",
     generated_case(category="execution", tags='tags: ["execution", "edge_case"]\n'), "fail", "tags must match"),
    ("a generated case has no tag for its category",
     generated_case(category="execution"), "fail", "tags must match"),
    ("a case with no category needs no tag", generated_case(category=None), "pass"),
    ("target_skills is a string", generated_case(target_skills="demo"), "fail", "must be a list"),
    ("a case was never generated", generated_case(name="old"), "fail", "no generated case"),

    # Crashes: malformed JSON types must report a violation, never traceback.
    ("plugin.json is a list", {"plugin": [{"name": "demo"}]}, "fail"),
    ("author is a string", {"plugin": {**GOOD_PLUGIN, "author": "Rahul"}}, "fail"),
    ("test_cases is a dict", {"evals": {**GOOD_EVAL, "test_cases": {"t1": {"id": "x"}}}}, "fail"),
    ("dimension weights are strings",
     {"evals": {**GOOD_EVAL, "dimensions": {k: "0.2" for k in GOOD_EVAL["dimensions"]}}}, "fail"),
    ("SKILL.md is not UTF-8", {"skill_bytes": b"\xff\xfe---\nname: demo\n---\n"}, "fail"),
    ("marketplace plugin entries are strings",
     {"marketplace": {"name": "m", "plugins": ["demo"]}}, "fail"),
    ("marketplace source is a number",
     {"marketplace": {"name": "m", "plugins": [{"name": "demo", "source": 1, "description": "d"}]}}, "fail"),

    # False negatives: malformed frontmatter that used to pass.
    ("allowed-tools buried below metadata's children", {"skill": SKILL_DEEP_NESTING},
     "fail", "missing or empty 'allowed-tools'"),
    ("frontmatter indented with tabs", {"skill": SKILL_TAB_INDENTED}, "fail"),

    # False positives: valid YAML that used to be rejected.
    ("allowed-tools written as a YAML list", {"skill": SKILL_TOOLS_AS_LIST}, "pass"),
    ("allowed-tools as a same-indent list, followed by a sibling key",
     {"skill": SKILL_TOOLS_AS_FLAT_LIST}, "pass"),

    ("Claude Code fields under metadata", {"skill": SKILL_FIELDS_UNDER_METADATA},
     "fail", "'allowed-tools' is under 'metadata'"),
    ("argument-hint under metadata",
     {"skill": GOOD_SKILL.replace("allowed-tools", "metadata:\n  argument-hint: x\nallowed-tools")},
     "fail", "'argument-hint' is under 'metadata'"),
    ("several commands in one Bash rule",
     {"skill": skill_with_tools('"Read, Bash(ls:*, cat:*)"')}, "fail", "one rule per command"),
    ("several commands in one Bash rule in a list",
     {"skill": skill_with_tools('\n  - Read\n  - Bash(ls:*, npx tsc:*)')}, "fail", "one rule per command"),
    ("exact commands in one Bash rule",
     {"skill": skill_with_tools('"Read, Bash(git status, git diff)"')}, "fail", "one rule per command"),
    ("space wildcards in one Bash rule",
     {"skill": skill_with_tools('"Read, Bash(ls *, cat *)"')}, "fail", "one rule per command"),
    ("an exact command before a wildcard in one Bash rule",
     {"skill": skill_with_tools('"Read, Bash(git diff, ls:*)"')}, "fail", "one rule per command"),
    ("a Bash rule with a quoted script path",
     {"skill": skill_with_tools("'Read, Bash(python3 \"${CLAUDE_SKILL_DIR}/x.py\" *), Bash(ls:*)'")}, "pass"),
    ("one Bash rule per command",
     {"skill": skill_with_tools('"Read, Bash(ls:*), Bash(python3 ${CLAUDE_SKILL_DIR}/x.py:*), Bash(git diff)"')}, "pass"),
    ("top-level frontmatter still requires allowed-tools",
     {"skill": SKILL_TOP_LEVEL_NO_TOOLS}, "fail", "missing or empty 'allowed-tools'"),
    ("eval source in <name>-evals/", {"evals_dir": "demo-evals"}, "pass"),
    ("eval source in <name>-evals/ is still validated",
     {"evals_dir": "demo-evals", "evals": {**GOOD_EVAL, "project": ""}},
     "fail", "missing or empty 'project'"),

    # Hook-only plugins: hooks/hooks.json stands in for the skill tree.
    ("a hook-only plugin with a command hook passes", hook_only(), "pass"),
    ("a hook-only plugin with a function-hook module passes",
     hook_only(hooks=GOOD_MODULE_HOOKS, hook_files=GOOD_MODULE_FILES), "pass"),
    ("a plugin may ship a skill and hooks together",
     {"hooks": GOOD_HOOKS, "hook_files": GOOD_HOOK_FILES}, "pass"),
    ("a plugin with neither a skill nor hooks", {"with_skill": False},
     "fail", "ships neither a skill"),
    ("hooks.json is not valid JSON", hook_only(hooks=None, hooks_text="{not json"),
     "fail", "invalid JSON"),
    ("hooks.json is a list", hook_only(hooks=[GOOD_HOOKS]), "fail", "must be a JSON object"),
    ("hooks.json declares no hooks and no modules", hook_only(hooks={"hooks": {}}),
     "fail", "declares no hooks"),
    ("hooks.json 'hooks' is a list", hook_only(hooks={"hooks": ["PostToolUse"]}),
     "fail", "'hooks' must be an object"),
    ("hooks.json 'modules' is a string", hook_only(hooks={"modules": "./register.ts"}),
     "fail", "'modules' must be a list"),
    ("a command hook points at a script the plugin does not ship",
     hook_only(hook_files={}), "fail", "hooks/tick.sh"),
    ("a module the plugin does not ship",
     hook_only(hooks=GOOD_MODULE_HOOKS, hook_files={}), "fail", "register.ts"),
    ("a module path that climbs out of the plugin",
     hook_only(hooks={"modules": ["../../other/register.ts"]}, hook_files={}),
     "fail", "outside the plugin"),

    # Every spelling of the plugin root is checked, not only "${CLAUDE_PLUGIN_ROOT}/".
    ("an unbraced $CLAUDE_PLUGIN_ROOT path to a shipped script passes",
     hook_only(hooks=command_hooks("bash $CLAUDE_PLUGIN_ROOT/hooks/tick.sh")), "pass"),
    ("an unbraced $CLAUDE_PLUGIN_ROOT path to a missing script",
     hook_only(hooks=command_hooks("bash $CLAUDE_PLUGIN_ROOT/hooks/gone.sh")),
     "fail", "hooks/gone.sh"),
    ("a root quoted by itself with a shipped script passes",
     hook_only(hooks=command_hooks('bash "${CLAUDE_PLUGIN_ROOT}"/hooks/tick.sh')), "pass"),
    ("a root quoted by itself with a missing script",
     hook_only(hooks=command_hooks('bash "${CLAUDE_PLUGIN_ROOT}"/hooks/gone.sh')),
     "fail", "hooks/gone.sh"),
    ("a plugin script run by a bare relative path",
     hook_only(hooks=command_hooks("bash hooks/tick.sh")), "fail", "CLAUDE_PLUGIN_ROOT"),
    ("a bare relative plugin script followed by shell punctuation",
     hook_only(hooks=command_hooks("bash 'hooks/tick.sh'; true")), "fail", "CLAUDE_PLUGIN_ROOT"),
    ("a relative path after cd into the plugin root passes",
     hook_only(hooks=command_hooks('cd "${CLAUDE_PLUGIN_ROOT}" && bash hooks/tick.sh')), "pass"),
    ("a relative path that is not a plugin file is left alone",
     hook_only(hooks=command_hooks("bash scripts/lint.sh")), "pass"),
    ("a plugin path outside a command field is not checked",
     hook_only(hooks={"hooks": {"PostToolUse": [{"hooks": [{
         "type": "command", "command": 'bash "${CLAUDE_PLUGIN_ROOT}/hooks/tick.sh"',
         "statusMessage": "see ${CLAUDE_PLUGIN_ROOT}/docs/gone.md"}]}]}}), "pass"),

    # Commands that reach a directory, a PATH entry, a glob or a computed name are valid.
    ("cd into a plugin directory passes",
     hook_only(hooks=command_hooks("cd ${CLAUDE_PLUGIN_ROOT}/hooks && ./tick.sh")), "pass"),
    ("a plugin directory on PATH passes",
     hook_only(hooks=command_hooks('PATH="${CLAUDE_PLUGIN_ROOT}/bin:$PATH" tick'),
               hook_files={**GOOD_HOOK_FILES, "bin/tick": "#!/bin/bash\n"}), "pass"),
    ("a missing plugin directory on PATH",
     hook_only(hooks=command_hooks('PATH="${CLAUDE_PLUGIN_ROOT}/bin:$PATH" tick')),
     "fail", "'bin'"),
    ("a glob under a plugin directory passes",
     hook_only(hooks=command_hooks("for f in ${CLAUDE_PLUGIN_ROOT}/hooks/*.sh; do bash $f; done")),
     "pass"),
    ("a script name completed by a variable passes",
     hook_only(hooks=command_hooks("bash ${CLAUDE_PLUGIN_ROOT}/hooks/tick-$OS.sh")), "pass"),
    ("a computed script name under a misspelled directory",
     hook_only(hooks=command_hooks("bash ${CLAUDE_PLUGIN_ROOT}/hoks/tick-$OS.sh")),
     "fail", "'hoks'"),
    ("the plugin root itself passes",
     hook_only(hooks=command_hooks("ls ${CLAUDE_PLUGIN_ROOT}/.")), "pass"),
    ("a module that is a directory",
     hook_only(hooks={"modules": ["./lib"]},
               hook_files={**GOOD_MODULE_FILES, "hooks/lib/index.ts": ""}),
     "fail", "is not a file"),

    # Paths come straight from JSON, so the unusable ones must be reported, not raised.
    ("a module path with a NUL byte",
     hook_only(hooks={"modules": ["a\u0000b"]}, hook_files=GOOD_MODULE_FILES),
     "fail", "not a usable path"),
    ("a command path with a NUL byte",
     hook_only(hooks=command_hooks("bash ${CLAUDE_PLUGIN_ROOT}/hooks/a\u0000b.sh")),
     "fail", "not a usable path"),
    # Python 3.14 stopped raising here, so the wording varies by version; the report does not.
    ("a module path longer than the filesystem allows",
     hook_only(hooks={"modules": ["./" + "a" * 5000]}, hook_files=GOOD_MODULE_FILES),
     "fail", "module './aaaa"),
    ("a module path with a lone surrogate",
     hook_only(hooks=None, hooks_text='{"modules": ["./\\ud800.ts"]}',
               hook_files=GOOD_MODULE_FILES),
     "fail", "not a usable path"),

    # An event has to carry hooks to count as shipping any.
    ("a hook event with no entries", hook_only(hooks=event_hooks([])),
     "fail", "non-empty list"),
    ("a hook event that is a bare command string", hook_only(hooks=event_hooks("bash tick.sh")),
     "fail", "non-empty list"),
    ("a hook event entry that is not an object", hook_only(hooks=event_hooks(["bash tick.sh"])),
     "fail", "non-empty list"),
    ("a hook event entry with no hooks of its own", hook_only(hooks=event_hooks([{}])),
     "fail", "'hooks' list"),
    ("a hook event entry whose hooks list is empty",
     hook_only(hooks=event_hooks([{"matcher": "Bash", "hooks": []}])), "fail", "'hooks' list"),

    # hooks/hooks.json is the one place this repo keeps hooks.
    ("plugin.json declares hooks inline",
     {"plugin": {**GOOD_PLUGIN, "hooks": GOOD_HOOKS["hooks"]}}, "fail", "declares 'hooks'"),
    ("plugin.json points at a hooks file",
     hook_only(plugin={**GOOD_PLUGIN, "hooks": "./hooks/hooks.json"}), "fail", "declares 'hooks'"),
    ("a hooks/ directory with no hooks.json beside a skill",
     {"hook_files": {"hooks/tick.sh": "#!/bin/bash\n"}}, "fail", "must hold hooks/hooks.json"),
    ("a hooks/ directory with no hooks.json and no skill",
     {"with_skill": False, "hook_files": {"hooks/tick.sh": "#!/bin/bash\n"}},
     "fail", "must hold hooks/hooks.json"),

    # Hooks have no eval suite, so a hook plugin has to ship a test.
    ("a command-hook plugin with no test file",
     hook_only(hook_files={"hooks/tick.sh": "#!/bin/bash\n"}), "fail", "ships no tests"),
    ("a module plugin with no test file",
     hook_only(hooks=GOOD_MODULE_HOOKS, hook_files={"hooks/register.ts": ""}),
     "fail", "ships no tests"),
    ("a python hook test counts",
     hook_only(hook_files={"hooks/tick.sh": "#!/bin/bash\n", "hooks/test_tick.py": ""}), "pass"),

    ("a hook-only plugin is still held to the plugin.json contract",
     hook_only(plugin={**GOOD_PLUGIN, "keywords": []}), "fail", "'keywords'"),
    ("a broken skill is still reported when hooks are present",
     {"hooks": GOOD_HOOKS, "hook_files": GOOD_HOOK_FILES, "skill": SKILL_TOP_LEVEL_NO_TOOLS},
     "fail", "missing or empty 'allowed-tools'"),

    ("outcome execution suite needs no weighted dimensions or fixtures",
     outcome_suite(), "pass"),
    ("outcome simulation suite declares its simulation boundary",
     outcome_suite(case={
         "mode": "simulation",
         "runner_context": "SIMULATION MODE: do not issue real tool calls. Use supplied evidence.",
     }), "pass"),
    ("outcome suite rejects legacy dimensions",
     outcome_suite(dimensions=GOOD_EVAL["dimensions"]), "fail", "'dimensions' is not allowed"),
    ("outcome suite requires outcome measurement",
     outcome_suite(measurement="process"), "fail", "'measurement' must be 'outcomes'"),
    ("outcome suite retains project validation", outcome_suite(project=""),
     "fail", "missing or empty 'project'"),
    ("outcome suite retains matching skill name validation", outcome_suite(skill_name="other"),
     "fail", "does not match plugin 'demo'"),
    ("outcome suite rejects duplicate case ids",
     outcome_suite(test_cases=GOOD_OUTCOME_EVAL["test_cases"] * 2),
     "fail", "duplicate test case id 'TC-1'"),
    ("outcome suite rejects duplicate check ids",
     outcome_suite(case={"checks": GOOD_OUTCOME_EVAL["test_cases"][0]["checks"] * 2}),
     "fail", "duplicate check id 'artifact-contract'"),
]

for version in (2, 4, None, True, "3", 3.0):
    CASES.append((
        f"explicit unsupported schema version {version!r} cannot route to legacy validation",
        {"evals": {**GOOD_EVAL, "schema_version": version}},
        "fail", "unsupported 'schema_version'",
    ))

for field in ("id", "name", "prompt"):
    for value in (None, " ", ["not-a-string"]):
        CASES.append((
            f"outcome case {field} rejects {value!r}", outcome_suite(case={field: value}),
            "fail", f"'{field}' must be a nonempty string",
        ))

for mode in (None, "live", ["execution"]):
    CASES.append((
        f"outcome case rejects mode {mode!r}", outcome_suite(case={"mode": mode}),
        "fail", "'mode' must be 'simulation' or 'execution'",
    ))

for context in (None, "Use no real tools.", " SIMULATION MODE: do not issue real tool calls."):
    CASES.append((
        f"simulation rejects missing or misplaced boundary {context!r}",
        outcome_suite(case={"mode": "simulation", "runner_context": context}),
        "fail", "'runner_context' must start with",
    ))

for field in ("test_cases", "checks"):
    for value in ([], {}, "checks"):
        kwargs = outcome_suite(**{field: value}) if field == "test_cases" else outcome_suite(case={field: value})
        CASES.append((
            f"outcome {field} rejects {value!r}", kwargs, "fail", f"'{field}' must be a nonempty list",
        ))

CASES += [
    ("outcome case must be an object", outcome_suite(test_cases=["case"]),
     "fail", "test case at index 0 must be an object"),
    ("outcome check must be an object", outcome_suite(case={"checks": ["check"]}),
     "fail", "check at index 0 must be an object"),
]

for field, values in {
    "id": (None, " ", ["id"]),
    "description": (None, " ", 4),
    "method": (None, "regex", ["artifact"]),
    "required": (None, 1, "true"),
}.items():
    message = {
        "id": "'id' must be a nonempty string",
        "description": "'description' must be a nonempty string",
        "method": "'method' must be 'artifact', 'judgment', or 'trace'",
        "required": "'required' must be a boolean",
    }[field]
    for value in values:
        check = {**GOOD_OUTCOME_EVAL["test_cases"][0]["checks"][0], field: value}
        CASES.append((
            f"outcome check {field} rejects {value!r}", outcome_suite(case={"checks": [check]}),
            "fail", message,
        ))

for method in ("artifact", "judgment", "trace"):
    check = {**GOOD_OUTCOME_EVAL["test_cases"][0]["checks"][0], "method": method, "required": False}
    CASES.append((
        f"outcome check supports {method} and optional checks",
        outcome_suite(case={"checks": [check]}), "pass",
    ))


GOOD_AGENT = """---
name: helper
description: Reads files for the demo skill.
tools: Read, Glob, Grep
---

Answer the question.
"""


SKILL_WITH_AGENT = GOOD_SKILL + "\nStart a `demo:helper` subagent.\n"


def agent(text=GOOD_AGENT, filename="helper.md", skill=SKILL_WITH_AGENT, **kwargs):
    return {"skill": skill, "hook_files": {f"agents/{filename}": text}, **kwargs}


def agent_tools(value):
    return agent(GOOD_AGENT.replace("tools: Read, Glob, Grep", f"tools:{value}"))


CASES += [
    ("an agent beside a skill passes", agent(), "pass"),
    ("an agent without tools can use every tool",
     agent(GOOD_AGENT.replace("tools: Read, Glob, Grep\n", "")),
     "fail", "plain comma-separated line"),
    ("an agent with an empty tools line", agent(GOOD_AGENT.replace(" Read, Glob, Grep", "")),
     "fail", "plain comma-separated line"),
    ("an agent name that isn't the file name", agent(filename="other.md"),
     "fail", "does not match the file name"),
    ("an agent without a name", agent(GOOD_AGENT.replace("name: helper\n", "")),
     "fail", "frontmatter missing 'name'"),
    ("an agent without a description",
     agent(GOOD_AGENT.replace("description: Reads files for the demo skill.\n", "")),
     "fail", "missing or empty 'description'"),
    ("an agent without frontmatter", agent("Answer the question.\n"),
     "fail", "missing YAML frontmatter"),
    ("an agent with an empty quoted description",
     agent(GOOD_AGENT.replace("Reads files for the demo skill.", '""')),
     "fail", "missing or empty 'description'"),
    ("an agent with only a comment for a description",
     agent(GOOD_AGENT.replace("Reads files for the demo skill.", "# todo")),
     "fail", "missing or empty 'description'"),
    ("an agent with one tool passes", agent_tools(" Read"), "pass"),
    ("an agent with an MCP tool and a Bash rule passes",
     agent_tools(" mcp__my-server__find, Bash(git diff:*)"), "pass"),
    ("a directory named like an agent", agent(filename="x.md/notes.txt", skill=GOOD_SKILL),
     "fail", "not a regular file"),
    ("a broken symlink named like an agent", agent(links={"agents/x.md": "missing.md"}),
     "fail", "not a regular file"),
    ("an agent its SKILL.md never names", agent(skill=GOOD_SKILL),
     "fail", "never names 'demo:helper'"),
    ("a SKILL.md that names a missing agent",
     agent(skill=SKILL_WITH_AGENT + "\nOr `demo:gone`.\n"),
     "fail", "names 'demo:gone', but agents/gone.md doesn't exist"),
    ("a SKILL.md that names a missing agent, with no agents folder",
     {"skill": SKILL_WITH_AGENT}, "fail", "names 'demo:helper'"),
    ("a SKILL.md that names its own skill passes",
     {"skill": GOOD_SKILL + "\nRun `demo:demo`.\n"}, "pass"),
]

for label, value in {
    "an inline list": " [Read, Glob]",
    "a block list": "\n  - Read\n  - Glob",
    "an empty string": ' ""',
    "only a comment": " # Read",
    "a folded block": " >\n  Read, Glob",
}.items():
    CASES.append((f"agent tools written as {label}", agent_tools(value), "fail", "plain comma-separated line"))


def main():
    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        for index, case in enumerate(CASES):
            description, kwargs, expected, *required_output = case
            root = build_tree(Path(tmp) / f"case{index}", **kwargs)
            result = subprocess.run(
                [sys.executable, str(VALIDATOR), str(root)], capture_output=True, text=True
            )
            output = result.stdout + result.stderr
            crashed = "Traceback" in output
            actual = "pass" if result.returncode == 0 else "fail"

            message_matches = not required_output or required_output[0] in output
            if actual == expected and not crashed and message_matches:
                print(f"  ok    {description}")
                continue

            failures += 1
            reason = "crashed with a traceback" if crashed else f"expected {expected}, got {actual}"
            if not message_matches:
                reason += f"; missing diagnostic {required_output[0]!r}"
            print(f"  FAIL  {description} ({reason})")
            print("        " + output.strip()[:300].replace("\n", "\n        "))

    print()
    print(f"{len(CASES) - failures}/{len(CASES)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
