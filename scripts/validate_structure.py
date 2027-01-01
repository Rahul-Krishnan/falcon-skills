#!/usr/bin/env python3
"""Validate that every plugin in this marketplace follows the canonical layout.

The canonical layout:

    plugins/<name>/
      .claude-plugin/plugin.json         required
      skills/<name>/                     a skill plugin; dir name == plugin name
        SKILL.md                         required
        <name>-evals/eval_criteria.json  required eval source (legacy: evals/eval_criteria.json)
        evals/                           generated native cases (claude plugin eval)
        references/                      optional
      agents/<agent>.md                  optional subagents the skill starts
      hooks/hooks.json                   a hook plugin; command hooks and/or modules

A plugin ships a skill, hooks, or both, and must ship at least one. Hooks carry no eval
suite: they are code, so their tests sit beside them rather than in eval_criteria.json.
What is checked instead is that every script or module hooks.json points at is in the
plugin, since a missing one fails only at install time, on someone else's machine.

`references/` is deliberately unchecked. Only hindsight has content worth splitting
out, and requiring empty dirs elsewhere would be cargo-culting.

Descriptions are checked for presence, not for prose. marketplace.json, plugin.json,
and SKILL.md each describe the same plugin to a different reader (a browser, the
loader, and the model deciding whether to invoke), so their wording should differ.
What must agree across all three is the plugin `name`.

Malformed input must produce a violation, never a traceback. This runs in CI, where a
stack trace tells you far less than "plugin.json: 'author' must be an object". Every
value read out of JSON is therefore type-checked before use.

Stdlib only, so CI needs no install step.

Usage: python3 scripts/validate_structure.py [repo_root]
Exit 0 when clean, 1 with a violation list otherwise.
"""

import json
import re
import sys
from pathlib import Path

EVAL_DIMENSIONS = {
    "task_completion",
    "invocation",
    "efficiency",
    "best_practices",
    "business_impact",
}
PLUGIN_JSON_FIELDS = ["name", "description", "version", "keywords"]
TEST_CASE_FIELDS = ["id", "name", "prompt", "checks"]

# Paths a command hook reaches inside the plugin. The root is spelled three ways in
# practice: ${CLAUDE_PLUGIN_ROOT}/x, $CLAUDE_PLUGIN_ROOT/x and "${CLAUDE_PLUGIN_ROOT}"/x.
# The path ends at shell syntax, and the second group records when it ended at an
# expansion or glob, where only the directory in front of it can be checked.
PLUGIN_ROOT_PATH_RE = re.compile(
    r"\$(?:\{CLAUDE_PLUGIN_ROOT\}|CLAUDE_PLUGIN_ROOT\b)\"?/([^\s\"'\\;|&):$<>,*?]+)([$*?])?"
)
HOOK_TEST_GLOBS = ("test_*.sh", "test_*.py", "*.test.ts")

KEY_RE = re.compile(r"^( *)([\w-]+):\s*(.*?)\s*$")
SEQ_ITEM_RE = re.compile(r"^( *)-\s+(.*?)\s*$")
AGENT_TOOL = r"[A-Za-z][\w-]*(?:\([^()\n]*\))?"
AGENT_TOOLS_RE = re.compile(rf"^tools:[ \t]*{AGENT_TOOL}(?:[ \t]*,[ \t]*{AGENT_TOOL})*[ \t]*$", re.M)
# Bash(ls:*, cat:*) is read as one command pattern, so it matches neither command.
GROUPED_BASH_RE = re.compile(r"Bash\([^)]*,")
BLOCK_SCALARS = (">", "|", ">-", "|-", ">+", "|+")

# Plugins are published from a live install, so paths that only exist on the author's
# machine ride along unless something stops them: an absolute macOS home, or a personal
# project tree under ~/Projects. Paths under ~/.claude are the same for every user.
MACHINE_PATH_RE = re.compile(
    r"/Users/[^/\s\"'`]+|(?:~|\$HOME|\$\{HOME\})/Projects(?![\w-])"
)
GENERATED_DIRS = {"__pycache__", "grades", "output", "node_modules"}


class Violations:
    def __init__(self):
        self.items = []

    def add(self, path, message):
        self.items.append((str(path), message))

    def report(self, root):
        for path, message in self.items:
            try:
                rel = Path(path).relative_to(root)
            except ValueError:
                rel = path
            print(f"  {rel}: {message}")


def unquote(value):
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def load_json(path, v):
    """Read and parse a JSON file. Returns None (after logging) on any failure."""
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        v.add(path, "not valid UTF-8")
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        v.add(path, f"invalid JSON: {exc}")
        return None


def parse_frontmatter(skill_md):
    """Return (fields, error) for the YAML frontmatter of a SKILL.md.

    Hand-rolled rather than PyYAML so CI stays dependency-free, which means it must be
    conservative about what it accepts. Two rules do the heavy lifting:

    Indent depth is tracked, not just a "somewhere under metadata" flag. Keys nested
    below `metadata:`'s immediate children are ignored, so a stray `allowed-tools`
    buried three levels deep in an unrelated block cannot satisfy the metadata check.

    Tabs in the indentation are rejected outright. YAML forbids them, so a real parser
    would fail on the file; accepting it here would green-light a SKILL.md that the
    actual loader cannot read.

    Top-level keys land as "key", metadata's immediate children as "metadata.key".
    Block scalars (`>`, `|`) become the sentinel BLOCK: for `description` that is a
    violation to report, not a value to read. Block sequences (`- item` lines) are
    joined into a comma-separated string, since callers only test them for presence.
    """
    try:
        text = skill_md.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None, "not valid UTF-8"

    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, "missing YAML frontmatter (no opening ---)"
    try:
        end = next(i for i, line in enumerate(lines[1:], 1) if line.strip() == "---")
    except StopIteration:
        return None, "unterminated YAML frontmatter (no closing ---)"

    body = lines[1:end]
    for line in body:
        if "\t" in line[: len(line) - len(line.lstrip())]:
            return None, "frontmatter indented with tabs; YAML forbids tab indentation"

    fields = {}
    in_metadata = False
    metadata_indent = None
    i = 0
    while i < len(body):
        line = body[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue

        match = KEY_RE.match(line)
        if not match:
            i += 1
            continue
        indent, key, value = len(match.group(1)), match.group(2), match.group(3)

        if indent == 0:
            in_metadata = key == "metadata"
            metadata_indent = None
            name = key
        elif in_metadata:
            if metadata_indent is None:
                metadata_indent = indent
            if indent != metadata_indent:
                i += 1  # nested deeper than metadata's own children; not a metadata key
                continue
            name = f"metadata.{key}"
        else:
            i += 1  # continuation of a top-level block scalar
            continue

        if value in BLOCK_SCALARS:
            fields[name] = "BLOCK"
        elif value:
            fields[name] = value
        else:
            items, j = [], i + 1
            while j < len(body):
                seq = SEQ_ITEM_RE.match(body[j])
                # YAML allows sequence items at the same indent as their key, not just
                # deeper. A sibling key cannot be mistaken for one: it has no leading "-".
                if seq and len(seq.group(1)) >= indent:
                    items.append(unquote(seq.group(2)))
                    j += 1
                elif not body[j].strip():
                    j += 1
                else:
                    break
            fields[name] = ", ".join(items)
            if items:
                i = j - 1
        i += 1

    return fields, None


def check_plugin_json(plugin_dir, name, v):
    manifest = plugin_dir / ".claude-plugin" / "plugin.json"
    if not manifest.is_file():
        v.add(manifest, "missing (every plugin needs a .claude-plugin/plugin.json)")
        return
    data = load_json(manifest, v)
    if data is None:
        return
    if not isinstance(data, dict):
        v.add(manifest, f"must be a JSON object, found {type(data).__name__}")
        return

    for field in PLUGIN_JSON_FIELDS:
        if not data.get(field):
            v.add(manifest, f"missing or empty required field '{field}'")

    author = data.get("author")
    if not isinstance(author, dict):
        v.add(manifest, "'author' must be an object with a 'name' (eg {\"name\": \"...\"})")
    elif not author.get("name"):
        v.add(manifest, "missing or empty required field 'author.name'")

    if data.get("name") and data["name"] != name:
        v.add(manifest, f"name '{data['name']}' does not match plugin dir '{name}'")

    if "hooks" in data:
        v.add(manifest, "declares 'hooks'; this repo keeps a plugin's hooks in hooks/hooks.json")


def check_machine_paths(plugin_dir, v):
    """Flag text files that name a path from the machine the plugin was published from."""
    for path in sorted(plugin_dir.rglob("*")):
        if not path.is_file():
            continue
        if GENERATED_DIRS & set(path.relative_to(plugin_dir).parts):
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue  # binary or unreadable; SKILL.md encoding is reported by its own check
        for number, line in enumerate(lines, 1):
            match = MACHINE_PATH_RE.search(line)
            if match:
                v.add(path, f"line {number}: machine-specific path '{match.group(0)}' "
                            "(use a path under ~/.claude or make it configurable)")
                break  # one report per file is enough to send someone to it


def check_skill_md(skill_dir, name, v):
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        v.add(skill_md, "missing (every skill needs a SKILL.md)")
        return

    fields, error = parse_frontmatter(skill_md)
    if error:
        v.add(skill_md, error)
        return

    if "name" not in fields:
        v.add(skill_md, "frontmatter missing 'name'")
    elif unquote(fields["name"]) != name:
        v.add(skill_md, f"frontmatter name '{unquote(fields['name'])}' does not match plugin '{name}'")

    description = fields.get("description")
    if not description:
        v.add(skill_md, "frontmatter missing or empty 'description'")
    elif description == "BLOCK":
        v.add(
            skill_md,
            "description uses a folded/literal block (> or |); use a quoted string. "
            "Block scalars inject newlines into the string the model matches on to "
            "decide whether to invoke this skill.",
        )

    for field in ("user-invocable", "allowed-tools", "argument-hint"):
        if f"metadata.{field}" in fields:
            v.add(skill_md, f"'{field}' is under 'metadata', where Claude Code ignores it; move it to the top level")
    if "user-invocable" not in fields:
        v.add(skill_md, "frontmatter missing 'user-invocable'")
    if GROUPED_BASH_RE.search(fields.get("allowed-tools", "")):
        v.add(
            skill_md,
            "'allowed-tools' groups several commands in one Bash rule, which approves "
            "none of them; write one rule per command, eg Bash(ls:*), Bash(cat:*)",
        )
    if not fields.get("allowed-tools"):
        v.add(
            skill_md,
            "frontmatter missing or empty 'allowed-tools'; without it the "
            "skill inherits the full default toolset",
        )
    # argument-hint is optional: only skills that take arguments need one.


def check_agents(plugin_dir, name, v):
    agents_dir = plugin_dir / "agents"
    for agent_md in sorted(agents_dir.glob("*.md")):
        if not agent_md.is_file():
            v.add(agent_md, "not a regular file")
            continue
        fields, error = parse_frontmatter(agent_md)
        if error:
            v.add(agent_md, error)
            continue
        if "name" not in fields:
            v.add(agent_md, "frontmatter missing 'name'")
        elif unquote(fields["name"]) != agent_md.stem:
            v.add(agent_md, f"frontmatter name '{unquote(fields['name'])}' does not match the file name")
        description = unquote(fields.get("description", ""))
        if not description.strip() or description.startswith("#"):
            v.add(agent_md, "frontmatter missing or empty 'description'")
        # parse_frontmatter joins a block list into one string, so read the line itself.
        if not AGENT_TOOLS_RE.search(agent_md.read_text(encoding="utf-8").split("\n---", 1)[0]):
            v.add(
                agent_md,
                "frontmatter needs 'tools' as one plain comma-separated line, eg tools: Read, Glob; "
                "without it the agent can use every tool, and Antigravity loads a list with "
                "tool names it doesn't know",
            )

    skill_md = plugin_dir / "skills" / name / "SKILL.md"
    if not skill_md.is_file():
        return
    text = skill_md.read_text(encoding="utf-8", errors="replace")
    named = set(re.findall(rf"`{re.escape(name)}:([\w-]+)`", text)) - {name}
    present = {path.stem for path in agents_dir.glob("*.md") if path.is_file()}
    for agent in sorted(present - named):
        v.add(skill_md, f"never names '{name}:{agent}', so nothing starts agents/{agent}.md")
    for agent in sorted(named - present):
        v.add(skill_md, f"names '{name}:{agent}', but agents/{agent}.md doesn't exist")


def check_evals(skill_dir, name, v):
    # The source lives in <name>-evals/; evals/ holds the native cases generated from it.
    # Older skills keep the source directly in evals/, which is still accepted.
    evals = skill_dir / f"{name}-evals" / "eval_criteria.json"
    if not evals.is_file():
        legacy = skill_dir / "evals" / "eval_criteria.json"
        if not legacy.is_file():
            v.add(evals, "missing (every skill needs an eval suite)")
            return
        evals = legacy
    data = load_json(evals, v)
    if data is None:
        return
    if not isinstance(data, dict):
        v.add(evals, f"must be a JSON object, found {type(data).__name__}")
        return

    if not data.get("project"):
        v.add(evals, "missing or empty 'project'")
    if data.get("skill_name") != name:
        v.add(evals, f"skill_name '{data.get('skill_name')}' does not match plugin '{name}'")

    if "schema_version" in data:
        if type(data["schema_version"]) is not int or data["schema_version"] != 3:
            v.add(evals, "unsupported 'schema_version'; expected integer 3 or an unversioned legacy suite")
            return
        check_outcome_suite(evals, data, v)
        return

    check_test_cases(evals, data.get("test_cases"), v)
    check_dimensions(evals, data.get("dimensions"), v)
    if evals.parent.name != "evals":
        check_generated_cases(skill_dir / "evals", name, data.get("test_cases"), v)


def loads_skill(grader, name):
    """True if this grader file passes when the skill is loaded, and only then."""
    fields, error = parse_frontmatter(grader)
    if error or unquote(fields.get("type", "")) != "tool_used" or unquote(fields.get("tool", "")) != "Skill":
        return False
    try:
        pattern = re.compile(unquote(fields.get("input_match", "")))
    except re.error:
        return False
    wanted = (f'{{"skill":"{name}"}}', f'{{"skill": "{name}:{name}"}}')
    others = ('{"skill": "other"}', f'{{"skill": "{name}-other"}}', f'{{"skill": "other-{name}"}}')
    return all(map(pattern.search, wanted)) and not any(map(pattern.search, others))


def check_generated_cases(generated, name, test_cases, v):
    """Check each generated case's tags, and that it tests whether the skill was loaded.

    `tags` must hold the source case's category, since `claude plugin eval --tag` picks
    cases by it.

    A case that targets the skill needs a tool_used grader for the Skill call. A slash
    command prompt must not have one: Claude Code loads the skill itself, so there is no
    call to find and the grader would always fail.
    """
    if not generated.is_dir() or not isinstance(test_cases, list):
        return
    folders = {}
    for prompt in sorted(generated.glob("*/prompt.md")):
        fields, error = parse_frontmatter(prompt)
        if error:
            v.add(prompt, error)
        else:
            tags = [unquote(t.strip()) for t in fields.get("tags", "").strip("[]").split(",")]
            folders[unquote(fields.get("name", ""))] = prompt.parent, tags
    for case in test_cases:
        if not isinstance(case, dict) or not all(isinstance(case.get(f), str) for f in ("name", "prompt")):
            continue
        found = folders.get(json.dumps(case["name"], ensure_ascii=False)[1:-1])
        if found is None:
            v.add(generated, f"no generated case named '{case['name']}'")
            continue
        folder, tags = found
        if case.get("category") and tags != [case["category"]]:
            v.add(folder / "prompt.md", f'tags must match the case\'s category: tags: ["{case["category"]}"]')
        targets = case.get("target_skills", [name])
        if not isinstance(targets, list):
            v.add(generated.parent / f"{name}-evals" / "eval_criteria.json",
                  f"test case '{case['name']}': 'target_skills' must be a list")
            continue
        slash = case["prompt"].lstrip().startswith("/")
        expected = name in targets and not slash
        graders = [g for g in sorted((folder / "graders").glob("*.md")) if loads_skill(g, name)]
        if expected and not graders:
            v.add(folder / "graders",
                  f"no 'tool_used' grader for loading {name}; add 00-loads-the-skill.md with "
                  f"tool: Skill and input_match: '\"skill\"\\s*:\\s*\"(?:[\\w-]+:)?{name}\"'")
        elif slash and graders:
            v.add(graders[0], "a slash command loads the skill with no Skill call, so this grader always fails")


def check_outcome_suite(evals, data, v):
    """Validate outcome assertions without inventing weights or a quality score."""
    if data.get("measurement") != "outcomes":
        v.add(evals, "'measurement' must be 'outcomes'")
    if "dimensions" in data:
        v.add(evals, "'dimensions' is not allowed in an outcome suite")

    cases = data.get("test_cases")
    if not isinstance(cases, list) or not cases:
        v.add(evals, "'test_cases' must be a nonempty list")
        return

    case_ids = set()
    for index, case in enumerate(cases):
        context = f"test case at index {index}"
        if not isinstance(case, dict):
            v.add(evals, f"{context} must be an object")
            continue
        for field in ("id", "name", "prompt"):
            value = case.get(field)
            if not isinstance(value, str) or not value.strip():
                v.add(evals, f"{context}: '{field}' must be a nonempty string")
            elif field == "id":
                if value in case_ids:
                    v.add(evals, f"duplicate test case id '{value}'")
                case_ids.add(value)

        if case.get("mode") not in ("simulation", "execution"):
            v.add(evals, f"{context}: 'mode' must be 'simulation' or 'execution'")
        elif case["mode"] == "simulation":
            prefix = "SIMULATION MODE: do not issue real tool calls."
            runner_context = case.get("runner_context")
            if not isinstance(runner_context, str) or not runner_context.startswith(prefix):
                v.add(evals, f"{context}: 'runner_context' must start with '{prefix}'")

        checks = case.get("checks")
        if not isinstance(checks, list) or not checks:
            v.add(evals, f"{context}: 'checks' must be a nonempty list")
            continue
        check_ids = set()
        for check_index, check in enumerate(checks):
            check_context = f"{context}, check at index {check_index}"
            if not isinstance(check, dict):
                v.add(evals, f"{check_context} must be an object")
                continue
            for field in ("id", "description"):
                value = check.get(field)
                if not isinstance(value, str) or not value.strip():
                    v.add(evals, f"{check_context}: '{field}' must be a nonempty string")
                elif field == "id":
                    if value in check_ids:
                        v.add(evals, f"{context}: duplicate check id '{value}'")
                    check_ids.add(value)
            if check.get("method") not in ("artifact", "judgment", "trace"):
                v.add(evals, f"{check_context}: 'method' must be 'artifact', 'judgment', or 'trace'")
            if not isinstance(check.get("required"), bool):
                v.add(evals, f"{check_context}: 'required' must be a boolean")


def check_test_cases(evals, test_cases, v):
    if not test_cases:
        v.add(evals, "missing or empty 'test_cases'")
        return
    if not isinstance(test_cases, list):
        v.add(evals, f"'test_cases' must be a list, found {type(test_cases).__name__}")
        return
    for index, case in enumerate(test_cases):
        if not isinstance(case, dict):
            v.add(evals, f"test case at index {index} must be an object, found {type(case).__name__}")
            continue
        missing = [f for f in TEST_CASE_FIELDS if not case.get(f)]
        if missing:
            v.add(evals, f"test case '{case.get('id', index)}' missing {', '.join(missing)}")
    # required_present / required_absent are per-case assertions, not schema. A case with
    # nothing to forbid should not carry an empty list saying so.


def check_dimensions(evals, dimensions, v):
    if not dimensions:
        v.add(evals, "missing 'dimensions' (the eval runner has no weights without it)")
        return
    if not isinstance(dimensions, dict):
        v.add(evals, f"'dimensions' must be an object, found {type(dimensions).__name__}")
        return

    if set(dimensions) != EVAL_DIMENSIONS:
        detail = []
        if EVAL_DIMENSIONS - set(dimensions):
            detail.append(f"missing {sorted(EVAL_DIMENSIONS - set(dimensions))}")
        if set(dimensions) - EVAL_DIMENSIONS:
            detail.append(f"unexpected {sorted(set(dimensions) - EVAL_DIMENSIONS)}")
        v.add(evals, f"dimensions keys wrong: {', '.join(detail)}")

    bad = [k for k, w in dimensions.items() if isinstance(w, bool) or not isinstance(w, (int, float))]
    if bad:
        v.add(evals, f"dimension weights must be numbers; {sorted(bad)} are not")
        return
    total = sum(dimensions.values())
    if abs(total - 1.0) > 1e-6:
        v.add(evals, f"dimension weights sum to {total}, expected 1.0")


def iter_commands(value):
    """Yield every string stored under a "command" key anywhere inside a parsed JSON value."""
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "command" and isinstance(item, str):
                yield item
            else:
                yield from iter_commands(item)
    elif isinstance(value, list):
        for item in value:
            yield from iter_commands(item)


def locate(plugin_dir, base, relative):
    """Resolve a path from hooks.json. Returns (target, inside the plugin), or None when the
    string cannot be a path at all (a NUL byte, a lone surrogate, a name too long)."""
    try:
        root = plugin_dir.resolve()
        target = (base / relative).resolve()
        target.exists()  # surfaces the errors a later exists()/is_file() would raise
    except (OSError, ValueError, RuntimeError):
        return None
    return target, target == root or root in target.parents


def check_hook_target(manifest, plugin_dir, base, relative, label, v, allow_dir=False):
    """A path hooks.json names must resolve inside the plugin: to a file, or for a command
    path to a file or directory, since commands also cd into and glob over directories."""
    located = locate(plugin_dir, base, relative)
    if located is None:
        v.add(manifest, f"{label} {relative!r} is not a usable path")
        return
    target, inside = located
    if not inside:
        v.add(manifest, f"{label} {relative!r} resolves outside the plugin")
    elif allow_dir and not target.exists():
        v.add(manifest, f"{label} {relative!r} does not exist in the plugin")
    elif not allow_dir and not target.is_file():
        v.add(manifest, f"{label} {relative!r} is not a file in the plugin")


def check_command(manifest, plugin_dir, command, v):
    if "CLAUDE_PLUGIN_ROOT" not in command:
        # Hooks run from the user's project, so a relative path to a plugin file works in
        # this repo and breaks once the plugin is installed.
        for token in command.split():
            token = token.strip("\"';&|()")
            if "/" not in token or token.startswith(("/", "~", "$", "-")):
                continue
            located = locate(plugin_dir, plugin_dir, token)
            if located and located[1] and located[0].is_file():
                v.add(manifest, f"command runs {token!r} relative to the working directory; "
                                "hooks run from the user's project, so reach plugin files "
                                "through ${CLAUDE_PLUGIN_ROOT}")
        return
    for relative, cut_short in PLUGIN_ROOT_PATH_RE.findall(command):
        if cut_short:
            relative = relative.rpartition("/")[0] or "."
        check_hook_target(manifest, plugin_dir, plugin_dir, relative, "command path", v,
                          allow_dir=True)


def check_hook_events(manifest, hooks, v):
    """Each event maps to a non-empty list of matcher groups, each carrying its own hooks."""
    for event, groups in hooks.items():
        if (not isinstance(groups, list) or not groups
                or not all(isinstance(group, dict) for group in groups)):
            v.add(manifest, f"'hooks.{event}' must be a non-empty list of objects")
            continue
        for group in groups:
            inner = group.get("hooks")
            if not isinstance(inner, list) or not inner:
                v.add(manifest, f"'hooks.{event}' entries each need a non-empty 'hooks' list")
                break


def check_hooks(plugin_dir, v):
    hooks_dir = plugin_dir / "hooks"
    manifest = hooks_dir / "hooks.json"
    if not manifest.is_file():
        v.add(manifest, "missing (a hooks/ directory must hold hooks/hooks.json)")
        return
    if not any(any(hooks_dir.glob(pattern)) for pattern in HOOK_TEST_GLOBS):
        v.add(hooks_dir, "ships no tests (add hooks/test_*.sh, hooks/test_*.py or hooks/*.test.ts)")

    data = load_json(manifest, v)
    if data is None:
        return
    if not isinstance(data, dict):
        v.add(manifest, f"must be a JSON object, found {type(data).__name__}")
        return

    hooks = data.get("hooks", {})
    modules = data.get("modules", [])
    if not isinstance(hooks, dict):
        v.add(manifest, f"'hooks' must be an object keyed by event, found {type(hooks).__name__}")
        return
    if not isinstance(modules, list):
        v.add(manifest, f"'modules' must be a list of paths, found {type(modules).__name__}")
        return
    if not hooks and not modules:
        v.add(manifest, "declares no hooks and no modules")
        return

    check_hook_events(manifest, hooks, v)
    for command in iter_commands(hooks):
        check_command(manifest, plugin_dir, command, v)
    # Module paths are relative to hooks.json itself.
    for module in modules:
        if not isinstance(module, str) or not module:
            v.add(manifest, "'modules' entries must be nonempty strings")
            continue
        check_hook_target(manifest, plugin_dir, manifest.parent, module, "module", v)


def check_marketplace(root, plugin_names, v):
    marketplace = root / ".claude-plugin" / "marketplace.json"
    if not marketplace.is_file():
        v.add(marketplace, "missing")
        return
    data = load_json(marketplace, v)
    if data is None:
        return
    if not isinstance(data, dict):
        v.add(marketplace, f"must be a JSON object, found {type(data).__name__}")
        return

    entries = data.get("plugins")
    if not isinstance(entries, list):
        v.add(marketplace, f"'plugins' must be a list, found {type(entries).__name__}")
        return

    listed = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            v.add(marketplace, f"plugin entry at index {index} must be an object, found {type(entry).__name__}")
            continue
        name = entry.get("name")
        if not name:
            v.add(marketplace, f"plugin entry at index {index} missing 'name'")
            continue
        listed.add(name)
        if not entry.get("description"):
            v.add(marketplace, f"plugin '{name}' missing 'description'")
        source = entry.get("source")
        if not isinstance(source, str) or not source:
            v.add(marketplace, f"plugin '{name}' has a missing or non-string 'source'")
        elif not (root / source).is_dir():
            v.add(marketplace, f"plugin '{name}' source '{source}' is not a directory")

    for name in sorted(plugin_names - listed):
        v.add(marketplace, f"plugin '{name}' exists on disk but is not listed")
    for name in sorted(listed - plugin_names):
        v.add(marketplace, f"plugin '{name}' is listed but has no directory under plugins/")


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    plugins_dir = root / "plugins"
    if not plugins_dir.is_dir():
        print(f"No plugins/ directory under {root}", file=sys.stderr)
        return 1

    v = Violations()
    plugin_dirs = sorted(p for p in plugins_dir.iterdir() if p.is_dir())
    names = {p.name for p in plugin_dirs}

    for plugin_dir in plugin_dirs:
        name = plugin_dir.name
        check_machine_paths(plugin_dir, v)
        check_plugin_json(plugin_dir, name, v)
        check_agents(plugin_dir, name, v)

        skill_dir = plugin_dir / "skills" / name
        has_skills = (plugin_dir / "skills").is_dir()
        has_hooks = (plugin_dir / "hooks").is_dir()
        if not has_skills and not has_hooks:
            v.add(plugin_dir, f"ships neither a skill (skills/{name}/SKILL.md) nor hooks (hooks/hooks.json)")
            continue
        if has_hooks:
            check_hooks(plugin_dir, v)
        if not has_skills:
            continue
        if not skill_dir.is_dir():
            v.add(skill_dir, f"missing (skill dir must be named after the plugin: skills/{name}/)")
            continue
        check_skill_md(skill_dir, name, v)
        check_evals(skill_dir, name, v)

    check_marketplace(root, names, v)

    if v.items:
        print(f"{len(v.items)} structure violation(s) across {len(plugin_dirs)} plugin(s):\n")
        v.report(root)
        print("\nCanonical layout is documented in CONTRIBUTING.md.")
        return 1

    print(f"{len(plugin_dirs)} plugin(s) match the canonical layout.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
