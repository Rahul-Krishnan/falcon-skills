# Contributing

How plugins in this repo are laid out, and what the validator checks.

## Plugin layout

Every plugin in this marketplace follows the same structure:

```
plugins/<name>/
  .claude-plugin/plugin.json         required
  skills/<name>/                     a skill plugin; dir name matches the plugin name
    SKILL.md                         required
    <name>-evals/eval_criteria.json  required, the eval source you edit
    evals/                           generated native cases for `claude plugin eval`
    references/                      optional
    scripts/                         optional
  agents/<agent>.md                  optional subagents the skill starts
  hooks/hooks.json                   a hook plugin; command hooks and/or modules
```

A plugin ships a skill, hooks, or both, and has to ship at least one.

A skill that shells out to its own script must not hardcode an install path. It runs
both as an installed plugin and as a local skill in `~/.claude/skills/`, and the script
lives in a different place in each. Write the path as
`"${CLAUDE_SKILL_DIR}/scripts/..."`, which Claude Code fills in when the skill loads, in
`SKILL.md` and in `allowed-tools`. It isn't filled in inside other files, such as references.
Keep the quotes, or the command breaks when the install path has a space. The rule needs the
same quotes, eg `Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/x.py" *)`, and matches only when the
command is on one line.

**`plugin.json`** needs `name`, `description`, `version`, `author.name`, and `keywords`.
Its `name` must match the plugin directory.

**`SKILL.md` frontmatter** needs `name` (matching the plugin), a `description`, and
`user-invocable` plus `allowed-tools`. `argument-hint` is optional and only belongs on
skills that take arguments. Put these three at the top level: Claude Code ignores them
under `metadata:`, so the validator rejects them there.

Write the `description` as a quoted string, never a folded block (`>`). It is the string
the model matches on to decide whether to invoke the skill, and a block scalar
inserts newlines into it.

Declare `allowed-tools` explicitly. A skill without it inherits the full default toolset,
which is more than any of these need. Write one Bash rule per command: `Bash(ls:*), Bash(cat:*)`
works, while `Bash(ls:*, cat:*)` approves neither. No rule covers `ls`, `cat` or `mkdir` on
paths outside the project, so use Read and Write for files in `/tmp`. Write also needs approval
under `~/.claude`, whatever the rules say, so a skill that saves there must handle a denial.
A typed reply clears a skill's approvals, so ask with `AskUserQuestion` if commands follow.

Name a state file after the session with `${CLAUDE_SESSION_ID}` in `SKILL.md`, so it can be found
again after a compaction. It is filled in only when the skill loads, and not in `allowed-tools`.
When it isn't filled in, get the same ID with `printenv CLAUDE_CODE_SESSION_ID`, allowed by that
exact rule. If a skill can run more than once in a session, give each run its own name. Other
accounts can read files that Write creates in `/tmp`, so put private ones in a folder with mode
0700, as `state_dir.py` in unslop-code does.

**`agents/<agent>.md`** is for a subagent that needs fewer tools than the default one, as in
crucible. Its frontmatter needs a `name` matching the file name, a `description`, and `tools`:
without `tools`, the subagent can use everything. The skill starts it as `<plugin>:<agent>`, and
needs a fallback for when it's installed without the plugin. Write `tools` as a plain line
(`tools: Read, Glob, Grep`), not a YAML list. Antigravity skips an agent written that way, but
loads one with a list, whose Claude Code tool names it doesn't know. The validator checks the
frontmatter, and that `SKILL.md` names every agent file and no missing one.

**`eval_criteria.json`** lives in `<name>-evals/` (older skills keep it directly in
`evals/`, which still validates). `evals/` is regenerated from it, so edit the source,
not the generated cases. The source needs `project`, a `skill_name` matching the plugin, and a
non-empty `test_cases` list where each case has `id`, `name`, `prompt`, and `checks`.
Hone uses `schema_version: 3` and `measurement: "outcomes"`. Each case declares
`mode` as `simulation` or `execution`; each check has an `id`, `description`,
`method` (`artifact`, `judgment`, or `trace`), and boolean `required`. Case IDs are
unique, as are check IDs within a case. Simulation context starts with
`SIMULATION MODE: do not issue real tool calls.` V3 has no weighted `dimensions`.

Each generated case needs a `tool_used` grader that checks the skill was loaded, in
`graders/00-loads-the-skill.md`. The validator checks for it. It isn't needed when the prompt starts
with a slash command, because Claude Code then loads the skill itself, with no Skill call to find,
or when the case has a `target_skills` list without the skill. Run the suites with
`claude plugin eval --ablation none`: by default, this grader is shown but doesn't count in the score.
The `tags` line in each generated `prompt.md` must match the case's `category`, since
`claude plugin eval --tag` picks cases by it. The validator checks that too.

Unversioned suites retain their legacy contract: a `dimensions` block with exactly
`task_completion`, `invocation`, `efficiency`, `best_practices`, and `business_impact`,
weighted to sum to 1.0. Their optional `required_present` and `required_absent` lists
remain per-case assertions. These legacy measurements are not v3 outcomes.

**`marketplace.json`** at the repo root must list every plugin, and every plugin it lists
must exist. Each entry needs a `name`, a `description`, and a `source` path that resolves
to a real directory. Adding a plugin directory without adding it here fails the check, and
so does the reverse.

Also add it to `README.md`: the table at the top, the install list, the list of skill commands
if it has a skill, the "Works with" table, and a section of its own. Update the plugin counts
there, and the line in the intro about Codex and Antigravity if it works in either. The
validator doesn't check any of this.

**`hooks/hooks.json`** makes a plugin a hook plugin, with or without a skill beside it.
It is the only place this repo keeps hooks: a `hooks` key in `plugin.json` fails the check,
and so does a `hooks/` directory with no `hooks.json`. The file needs a non-empty `hooks`
object, a non-empty `modules` list (function-hook modules), or both. Each event in `hooks`
maps to a non-empty list of matcher groups, each with its own non-empty `hooks` list.

Every path a command reaches through `CLAUDE_PLUGIN_ROOT` has to exist inside the plugin,
and every module path has to be a file there: a missing one would otherwise fail only
after someone installs it. A command with no `CLAUDE_PLUGIN_ROOT` that names a plugin file
by relative path (`bash hooks/tick.sh`) fails too, because hooks run from the user's
project. The command check reads paths, not shell, so a path built from a variable or a
glob is checked only as far as its directory.

Hooks carry no eval suite, so a hook plugin has to ship at least one test next to the
code: `hooks/test_*.sh`, `hooks/test_*.py` or `hooks/*.test.ts`. CI runs the `.sh` and
`.py` tests, and any `test_*.mjs`. Function-hook module tests (`*.test.ts`) need the Claude
Code CLI and run locally with `claude plugin test plugins/<name>`.

**`references/`** is optional. Use it when a skill has content worth splitting out of
SKILL.md, as hindsight does. Do not create an empty one just to make the trees match.

Descriptions in `marketplace.json`, `plugin.json`, and `SKILL.md` are intentionally
different: one is for a human browsing plugins, one is for the loader, and one is the
trigger string the model reads. They describe the same plugin to three different readers.
The `name` is what has to agree across all three.

**Machine-specific paths** fail the check. Plugins here are published from a live install,
so an absolute macOS home (`/Users/<name>`) or a personal project tree (`~/Projects`, also
spelled with `$HOME`) is reported in any file that reads as UTF-8 text. Generated
directories (`__pycache__`, `grades`, `output`, `node_modules`) are skipped. Use a path under
`~/.claude`, or make the location configurable.

## Checking it

```
python3 scripts/validate_structure.py
```

Exits non-zero and names each violation. It runs on every PR via
[.github/workflows/validate.yml](.github/workflows/validate.yml). Stdlib only, so there is
nothing to install.
