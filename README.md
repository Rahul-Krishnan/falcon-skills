# falcon-skills

A small marketplace of practical Claude Code skills and hooks. Ships twelve plugins: **hindsight**, **unslop-code**, **context-contradiction-checker**, **hone**, **big-brain**, **debate**, **crucible**, **enforce-trash** (deprecated), **time-tick**, **wrap-up-nudge**, **session-activity-monitor**, and **unslop-talk**.

## Quick Start

Add the marketplace, then install the plugin you want:

```
/plugin marketplace add Rahul-Krishnan/falcon-skills
/plugin install hindsight@falcon-skills
/plugin install unslop-code@falcon-skills
/plugin install context-contradiction-checker@falcon-skills
/plugin install hone@falcon-skills
/plugin install big-brain@falcon-skills
/plugin install debate@falcon-skills
/plugin install crucible@falcon-skills
/plugin install time-tick@falcon-skills
/plugin install wrap-up-nudge@falcon-skills
/plugin install session-activity-monitor@falcon-skills
/plugin install unslop-talk@falcon-skills
```

Then run them:

```
/hindsight
/unslop-code
/context-contradiction-checker
/hone <artifact-name>
/big-brain <idea, plan, or decision>
/debate <topic>
/crucible <question>
```

## Works with

These plugins are written for Claude Code. Codex and Antigravity can install all twelve from this repo, but **installing without an error doesn't mean a plugin works there**. This is what happened with Codex CLI 0.160.0 and 0.180.0 and the Antigravity CLI (`agy`) 1.6.5 and 1.6.6, in December 2026:

| Plugin | Claude Code | Codex | Antigravity |
|---|---|---|---|
| big-brain | Yes | Yes | Yes |
| debate | Yes | Yes, on Codex's own model | Yes, on Antigravity's own model |
| unslop-code | Yes | Yes | Yes |
| context-contradiction-checker | Yes | Partly: a full scan reads the project's `AGENTS.md` and Claude Code's files, but not `~/.codex` | Partly: a full scan reads the project's `AGENTS.md` and Claude Code's files, but not `~/.gemini` |
| crucible | Yes | Yes, once you let the other two CLIs run outside Codex's sandbox | Yes, but Codex may need to run outside Antigravity's sandbox |
| hone | Yes | No: it runs its tests through Claude Code | No: same reason |
| hindsight | Yes | No: it reads Claude Code's session history | No: same reason |
| enforce-trash (deprecated) | Yes | **No: `rm` is not blocked** | **No: `rm` is not blocked** |
| time-tick | Yes | Partly: the time comes with each prompt, not during a turn | No: it has no prompt hook |
| wrap-up-nudge | Yes | Yes | No: it has no prompt hook |
| session-activity-monitor | Yes | Partly: counts searches, but not file edits or subagents | No: it doesn't recognize Antigravity's tool calls |
| unslop-talk | Yes | Yes | No: it has no prompt hook |

For the four command-hook plugins (the last four rows), the Codex column comes from checking which hooks Codex loads and running the scripts on Codex-style input, not from a full session. hone and hindsight are marked No from how they're written, without a run. Codex also won't run a plugin's hooks until you trust them.

To install one in Codex:

```
codex plugin marketplace add Rahul-Krishnan/falcon-skills
codex plugin add big-brain@falcon-skills
```

In Antigravity, give the plugin's folder. The address of the whole repo installs all twelve:

```
agy plugin install https://github.com/Rahul-Krishnan/falcon-skills/tree/main/plugins/big-brain
```

## hindsight

Cross-session retrospective analysis for Claude Code. It reads your recent sessions, finds patterns you keep hitting (scope creep, repeated search cascades, constraint amnesia, stale rules), and proposes concrete fixes to your rules, memory, and workflow.

### What it does

- Scans your recent Claude Code transcripts (`~/.claude/projects/`) over a configurable window (default 14 days).
- Runs three parallel subagents: a transcript scanner, a memory auditor, and a workspace/config scanner.
- Synthesizes findings into a ranked list with severity and evidence, then suggests actions.
- Optionally generates a self-contained HTML report (`--viz`).
- Reports behavioral patterns only. It paraphrases, never quotes your conversations verbatim, and excludes personal, HR, and health topics.

### Usage

```
/hindsight                       # last 14 days, default analysis
/hindsight window=7d             # custom window
/hindsight --viz                 # also save a local HTML report
/hindsight --roast               # blunter tone on findings
/hindsight --human               # prioritize your-side patterns
/hindsight --ai                  # prioritize model-side patterns
/hindsight --auto                # apply safe changes without prompting
```

Flags combine, eg `/hindsight window=30d --roast --viz`.

### When to use it

- You feel like you keep making the same mistakes across sessions and want them named.
- Your CLAUDE.md / rules have drifted, contradict each other, or reference dead projects.
- You want a periodic checkup on your Claude Code workflow.

It is not for single-session questions like "what did I do last session." Those are session-history lookups, not cross-session retrospectives.

### Optional enhancements

- **session-history skill**: if installed, hindsight uses its `cclog.py` for a more robust transcript parser. Without it, hindsight falls back to a built-in parser.
- **A memory MCP server**: if you run one exposing `memory_recall`, the memory auditor will analyze your stored corrections and preferences for staleness and contradictions. Without it, that subagent is skipped.

- **Rule files outside `~/.claude/CLAUDE.md`**: if your standing rules live elsewhere, list them in `~/.claude/hindsight/config.json` (`rule_files` maps each file to what belongs in it, `context_files` are scanned but never auto-edited). Promoted rules and `--rules-only` edits go to the rule files. Without the config, or without a `rule_files` key, hindsight uses `~/.claude/CLAUDE.md`. An empty `rule_files` means no rules are auto-edited, and a config that can't be read or has an unknown key stops every auto-edit; hindsight logs its proposals for you instead.

None of these is required. Hindsight works on live transcripts alone.

### Limitations

- Needs `python3` on the PATH.
- Analysis quality depends on how much session history is on disk. A fresh machine with few sessions gives thin results. Widen the window with `window=30d`.
- Claude Code asks before writing under `~/.claude`, and an allow rule doesn't change that. An unattended `--auto` run that is denied keeps its reports and state in a private folder under `/tmp` and lists where, and logs rule edits as held back.
- To let `--auto` runs save their results anyway, add `"unattended_saves": true` to `~/.claude/hindsight/config.json`. It's off by default because it skips a prompt that Claude Code shows on purpose. It covers four things: `last-retro.json`, the changelog and the report under `~/.claude/hindsight/`, and new checklist lines in `~/.claude/state/overnight-flags.md`. Rule edits still need approval. The text comes from your past sessions, and later sessions may read it, so leave this off if those sessions handle content you don't trust.
- The full pipeline runs several minutes and spins up subagents.
- `--auto` never applies a change that loosens a safety rule, even with a narrow exception. That covers rules about confirmations, permissions, deletion, external actions, secrets, privacy, client data and which tests must run or pass. It logs those in `~/.claude/state/overnight-flags.md` for you to decide. This is an instruction to the model, not a hard block.
- Findings are heuristic. Review proposed changes before applying them (or use `--auto` only when you trust the window).

## unslop-code

Detect and roast AI code slop: the redundant, unreadable, over-complicated patterns that LLMs leave behind and that make a codebase painful to maintain.

### What it does

- Scans your uncommitted changes by default (`git status --porcelain`, which includes brand-new untracked files), or any files you point it at.
- Flags slop across a 13-pattern taxonomy: comments that narrate obvious code, vacuous tests (`assertTrue(True)`), abstraction inflation, phantom parameters, defensive over-engineering, dead code, corporate jargon, and chatbot bleed (assistant chatter that leaked into source).
- Rates each finding CRITICAL / HIGH / MEDIUM / LOW, with the snippet and a proposed fix.
- Lets you choose what to fix: all, by severity, one at a time, or report only.
- **Verifies behavior held.** After applying any fix it runs the narrowest available check (project test runner, else typecheck/lint) and reverts the fix if the check fails. Removing "dead" code that turned out to be load-bearing gets caught here, not in your next deploy.

### Usage

```
/unslop-code                     # scan uncommitted changes
/unslop-code src/parser.py       # scan specific files or directories
/unslop-code --auto              # non-interactive: report only, no fixes, no prompts
/unslop-code --auto-fix          # non-interactive: apply all fixes, each gated by the behavior check
/unslop-code --review            # read-only audit of an already-drafted cleanup (no edits)
```

`--review` audits a cleanup someone already drafted: it reads the diff (uncommitted changes, or the branch against its merge base), checks for over-removal and behavior drift, and returns `APPROVE` or `CHANGES NEEDED`. It never writes. Run it in a fresh session if you want the reviewer to be someone other than the agent that wrote the fixes.

### When to use it

- After an agent (or a person) has generated a lot of code quickly and you want the cruft named.
- Before a PR, to strip the tutorial comments and tautological tests.

It only finds surface-level code-quality issues. It's not a security audit, a performance profile, an architectural review, or a linter.

### Limitations

- Fix mode edits your files. Commit (or stash) before you let it write, so `git` is your undo. The default scan target is exactly the work you haven't committed yet. Use `--auto` for a read-only pass.
- The behavior gate is only as good as your project's tests. In a repo with no test command and no typecheck, it can't verify that a fix preserved behavior, and it says so rather than pretending otherwise.
- Slop detection is heuristic and has taste baked in, so some findings are judgment calls. Read them before you accept them.
- Fix modes need `python3` on the PATH to create the private folder for their undo copies. Without it, `--auto` and `--review` still report, but can't resume after a context compaction.

## context-contradiction-checker

Your Claude Code context accretes. You add a rule to CLAUDE.md, another to a skill, a third to a hook, and six months later they quietly contradict each other. Claude picks one and you never find out why it ignored the other. This skill finds those collisions.

### What it does

- Scans every active context source at both layers, user and project: `CLAUDE.md`, `./AGENTS.md`, `.claude/rules/*.md`, other `~/.claude/*.md` files, skills (`~/.claude/skills/` and `./.claude/skills/`), hooks, and `settings.json` / `settings.local.json` (hook triggers, tool permissions, behavioral flags). Cross-layer collisions, where a project rule quietly overrides a user rule, are the ones it most wants to catch.
- Extracts the directives and groups them by topic.
- Classifies each collision:
  - **CONFLICT**: two directives directly oppose each other ("always use tabs" vs "always use spaces").
  - **TENSION**: not contradictory, but confusing together ("be concise" vs "always explain your reasoning in detail").
  - **OVERLAP**: the same rule stated twice, wasting context window.
- Scores each finding 0-100 for confidence and reports only those at 70 or above, so you get real collisions instead of a wall of maybes.
- Offers an interactive fix menu.

### Usage

```
/context-contradiction-checker                          # full scan of all context sources
/context-contradiction-checker ~/.claude/CLAUDE.md      # single file, internal contradictions only
/context-contradiction-checker ./CLAUDE.md ~/.claude/CLAUDE.md   # compare two files
/context-contradiction-checker --auto                   # full scan, report only, no fix menu
```

`--auto` is non-interactive and can't be combined with file path arguments.

### When to use it

- Claude keeps ignoring a rule you're sure you wrote down.
- Your CLAUDE.md has grown by accretion and you've never audited it.
- You've just merged rules from several sources and want to know what fights.

It reads instruction files, not code. It's not a linter or a code reviewer.

### Limitations

- Needs `python3` on the PATH.
- Judgment calls are heuristic. A TENSION is a suggestion to look, not a verdict.
- It reports on the context sources it can find on disk. Rules that live only in a system prompt or an MCP server's instructions are invisible to it.
- Survives context compaction via a state file in `/tmp`, keyed on the session ID, but a very large context set still takes a while to walk.

## hone

Hone improves an existing skill, command, hook, or script by checking what it
produces on representative tasks. It preserves the user's requirements, compares a
candidate with the current version, and removes instructions that no longer help.
Model migrations can also compare each target with no skill loaded.

### What it does

- Defines outcome checks before editing, using actual output assertions and
  independent judgment where the task needs it.
- Separates capability advice, user preferences, and operational knowledge so a
  simpler skill still does the job the user asked for.
- Inspects artifacts and native execution logs. Executor-written summaries do not
  stand in for observed tool calls, and simulations stay distinct from real runs.
- Protects source edits and concurrent work with snapshots and a scope guard.
- Reports improvements, regressions, unchanged results, uncertainty, and blockers
  with evidence. It does not assign a composite grade.

### Usage

```text
/hone my-skill --auto
/hone hook my-hook --auto
/hone my-skill --confirm
/hone my-skill --rounds 2
/hone my-skill --with-baseline
/hone my-skill --run-id migration-check
/hone my-skill --resume /path/to/v3/state.json
```

`--rounds` is a maximum, not a requirement to keep editing. `--rounds 0` evaluates
without edits. `--auto` proceeds within existing authorization; it does not permit
publication or live external side effects. `--target` was retired because legacy
composite thresholds do not define outcome success.

### Evidence and compatibility

Each run writes a versioned `outcome-report.json` under
`~/skill-eval/<artifact>/<run-id>/`. Callers must read the exact run and verify its
identity. V2 reports, caches, and interrupted states remain historical records;
they cannot be compared with v3 outcomes or resumed into the new workflow.

Hone needs `python3` on the PATH. It currently orchestrates through Claude Code. Evaluating another model requires
an available harness and permissions for that target. The report identifies actual
models and configurations tested, missing evidence, and whether results came from
simulation or execution. A small suite can verify a specific repair without proving
that a skill is universally better or unnecessary.

Existing Python scorers are retained for historical consumers, and their interfaces
are unchanged. The live workflow uses the phase references and outcome checks,
not the legacy enrichment, process-compliance composite, or grade-driven loop.


## big-brain

Structured analysis of an idea, plan, proposal, or decision. It works through five dimensions in order, commits to a verdict on each, and ends with one overall call and the single thing to resolve first.

### What it does

- Covers feasibility, risk, alternatives, second-order effects, and what's missing. It never skips one or folds two together.
- Opens each dimension with a one-line verdict. "It depends" is not allowed; "Unclear" is, with what would settle it.
- Scales depth to the decision. A reversible choice that touches one component gets two or three sentences per dimension. An architecture or career decision gets full depth.
- Ends with a synthesis that connects the dimensions, an overall verdict (Proceed / Proceed with caveats / Rethink / Don't do this), and "the one thing" to fix or prove before moving.
- Invoked by name on something that isn't a decision or plan (a math problem, a factual question), it redirects without answering.

### Usage

```
/big-brain should we move auth from JWTs to server sessions
/big-brain review this plan: deprecate the v1 API over six months
/big-brain --auto build or buy a feature-flag service
```

With thin input it asks one clarifying question, then proceeds. `--auto` skips the question and states its assumption at the top. With no topic, or one that isn't a decision, `--auto` prints a one-line error and stops.

### When to use it

- You're about to commit to a plan and want it stress-tested first.
- You suspect the chosen approach was the first one that came to mind.
- You want the unstated assumptions named.

### Limitations

- It reasons from what you give it and what it can read in the repo. It does not research the market or run experiments.
- One model, one pass. For several models checking each other, or personas arguing, use a different tool.


## debate

Spawns subagents with assigned personas to argue a topic. Each one writes to a shared scratchpad, reads what the others wrote, and responds. It ends with a summary of where they disagreed. There is no forced consensus and no winner.

### What it does

- Runs one subagent per persona in parallel. Defaults are Advocate, Skeptic, and Realist; you can name your own.
- Round 1 is opening positions. In later rounds each persona reads every earlier statement and rebuts.
- Keeps personas committed. A Skeptic who starts agreeing has failed the role.
- Passes on what the personas need to know. If you say "debate this" about a plan in the conversation, they get a short neutral summary of it.
- Writes every statement to its own directory, `/tmp/debate-<timestamp>-<suffix>/`, so the full exchange is there to read afterward.
- Summarizes the core disagreements, what went undisputed, the sharpest exchange, and what stays unresolved.

### Usage

```
/debate should we rewrite the billing service in Go
/debate monorepo vs polyrepo --personas "Platform Lead, New Hire, On-Call Engineer"
/debate ship weekly or ship daily --rounds 3
/debate --auto should startups raise VC or bootstrap
```

`--rounds` defaults to 2 and caps at 4. `--auto` never stops to ask; without a topic it exits with the reason. If you name only one persona, it keeps yours and adds one to argue the other side.

If a persona fails, the debate goes on without it for that round. If every persona fails in a round, the debate stops and says so. If only one persona ever produces a statement, there is no summary.

### When to use it

- You want distinct viewpoints argued out, not a balanced summary.
- You want to hear how specific roles would react to a proposal.
- An idea needs to survive disagreement before you commit to it.

### Limitations

- Every persona is the same underlying model, so the diversity comes from the roles, not from different training. That model is Sonnet in Claude Code and the tool's own default in Codex or Antigravity.
- Cost grows with personas times rounds. Three personas over two rounds is six subagent runs.
- It maps a disagreement. It does not settle one.
- The files under `/tmp` can be read by other accounts on the same machine, and they can include details from your conversation. Delete the directory when you're done, or don't use this on a shared machine for anything private.


## crucible

Asks three different models the same question (Claude, Codex, and Gemini), checks whether they agree, and goes back to them on the points where they don't. The differing views come from different models, not from one model playing roles.

### What it does

- Searches the repo first and writes a self-contained question with file paths, patterns, and constraints. It leaves out secrets and personal details. Codex and Gemini get that question, not your conversation.
- Launches all three in parallel: a Claude subagent, `codex exec`, and `agy` for Gemini. Both CLIs run with file changes turned off. `agy` starts outside your repo, because it would run the repo's own hooks and MCP servers. Codex runs without your Codex rules, MCP servers, config, or the apps connected to your ChatGPT account.
- Scores each round as CONVERGED, PARTIAL, or DIVERGENT. PARTIAL triggers a follow-up aimed at the disagreement, up to three rounds. If it's still 2-1 after that, you get the majority's recommendation with the dissent spelled out.
- With no majority, it reports every position with vote counts and stops. It does not pick a winner.
- Writes a synthesis that attributes each point to the model that made it.
- Saves the question and every answer in a directory under `/tmp`, so a finished answer isn't requested twice and you can read the originals.

### Usage

```
/crucible should this entity live in Postgres or DynamoDB
/crucible --auto is the retry logic in the sync worker safe under partial failure
```

### Requirements and consent

- The `codex` CLI and the `agy` (Antigravity) CLI, both signed in. The `agy` call also needs `python3` on the PATH. If one is missing, crucible carries on with two models. If both are, it falls back to three Claude subagents with different roles and says so.
- It also runs from Codex and Antigravity. The tool you're in answers for its own model and calls the other two, so there you need the `claude` CLI signed in instead of that tool's own, version 2.1.169 or later. Their sandboxes can block those calls, so expect to be asked to let them run outside the sandbox. If you run Antigravity on a Claude model, only two models answer: Claude and Codex.
- Crucible sends code context from your repo to Anthropic, OpenAI and Google, through the tool you're in and the other two CLIs. The first run in a repo asks whether to allow that and records the answer in `~/.config/falcon-skills/crucible-consent.json`, outside the repo, so a repo you clone can't answer for you. A repo can opt out for everyone by committing `.claude/crucible.json` containing `{"external_models": false}`. An answer saved as `true` by an earlier version covers OpenAI and Google only, so Codex and Antigravity ask about Anthropic before calling `claude`. Unattended runs never ask: they skip any provider you haven't allowed, and with no recorded consent they use only the tool you're in.
- **Using only the tool you're in is enforced only in Claude Code, with the plugin installed.** There, the reviewers can only read files. In Antigravity, the skill starts reviewers that can't run commands, but that depends on the model following it. In Codex, a plugin can't limit reviewers at all: they're told not to run other AI tools, but nothing blocks them. In one of our Codex tests, before we added that instruction, a reviewer ran `claude` because the repo's `AGENTS.md` named a Claude model. If the question must not reach another provider, don't rely on this setting alone in Codex, in Antigravity, or in Claude Code if you copied the skill without installing the plugin.
- **The CLIs can open files themselves**, anywhere your account can read, inside or outside the repo. What each one reads goes to its provider. If that isn't acceptable, choose to use only the tool you're in. Its own provider still gets the context.
- Your `agy` rules that deny reading a file or folder still apply to Gemini, and so do ones that ask first, which count as a no here. That includes rules you saved for other `agy` projects, so one that denies `read_file(src)` elsewhere blocks `src` in this repo too. If a rule blocks crucible's own question file, Gemini is skipped with an error that names the rule. Don't rely on wildcard rules such as `read_file(*.pem)`: in our tests `agy` 1.6.6 ignored them.
- Gemini can't open `.env`, `.env.local`, `.env.development`, `.env.production`, `.env.staging`, `.npmrc`, `.pypirc`, `.netrc` or `.git-credentials` at the top of the repo, or anything in `.git`, `.vscode` or `.cache` there. **It can still open other files that hold secrets**, including `.env` files in subfolders. Add an `agy` rule with the full path for any it mustn't read.
- In Claude Code, the Claude reviewer runs on your session's model. To use another one for certain questions, say so in your `CLAUDE.md`, eg "use Opus for security and architecture reviews". From Codex or Antigravity, it runs on the model in your Claude user settings, or the `claude` CLI's default. Your instructions don't change that, and the report says so if they name a model.
- Codex runs its built-in default model, since it ignores `~/.codex/config.toml`. To pin one, add `-m <model>` to the `codex` command in the skill.
- Gemini runs on your `agy` default model, which has to be a Gemini model. `agy` can also run Claude models, and that answer would be counted as Gemini's. To pin one, add `--model` to the `ask_gemini.py` command in the skill, using a name from `agy models`.

### When to use it

- A design or architecture question where a wrong answer is expensive.
- You want disagreement surfaced before you commit, not after.

### Limitations

- Slow, and it spends tokens on three providers. Don't use it for quick factual lookups.
- Agreement between models is evidence, not proof. They can share a blind spot.
- The files under `/tmp` can be read by other accounts on the same machine.
- The Claude-only fallback is weaker than real model diversity.


## enforce-trash

> **Deprecated.** Claude Code's own permission rules now block most of what this plugin does, without a plugin. Use the rules below instead, unless Claude runs without approval prompts; then keep both. The plugin still installs and works, but it won't get updates and may be removed later.

### Use permission rules instead

Add this to `~/.claude/settings.json`, or to a project's `.claude/settings.json`. If you already have a `deny` list, add the rules to it:

```json
{
  "permissions": {
    "deny": [
      "Bash(rm:*)",
      "Bash(find *-exec* rm *)",
      "Bash(find *-ok* rm *)",
      "Bash(*sh -*c 'rm *)",
      "Bash(*sh -*c \"rm *)",
      "Bash(*sh -*c * rm *)"
    ]
  }
}
```

The first rule does most of the work. On Claude Code 2.1.358 it blocks `rm` at any path (`/bin/rm`, `./rm`), and inside compound commands, loops, `$(...)`, `sudo` and `xargs`. The [permissions docs](https://code.claude.com/docs/en/permissions) say a rule like this doesn't stop `/bin/rm`, so add `Bash(/bin/rm:*)` too if you want a backup. The other five rules are optional and catch the common forms of `find -exec` and `bash -c`. All of them apply to the Monitor tool as well.

The rules don't tell Claude what to do instead, so add a line to your `CLAUDE.md`:

```
Delete files with `trash <path>`, never `rm`. Never empty the Trash.
```

That needs a `trash` command on your PATH. macOS 15 and later ship one. On macOS 14 and earlier, and on Linux, install one such as `trash-cli`.

Tested on Claude Code 2.1.358 against the plugin's own 150 test commands. The first rule alone blocked 72 of the 104 that run `rm`, and all six blocked 83. They also blocked 3 of the 46 harmless ones, such as a commit message that quotes `sh -c 'rm x'`.

The optional rules block other harmless commands too:

- The last rule blocks `bash -c 'docker rm web'`, and even `git stash push -m "doc cleanup: drop rm call"`, because `push -m "doc ` looks like a shell with `-c`. Drop that rule if it gets in the way.
- The `-exec` rule blocks `find . -exec git rm {} +`, and a `find -exec grep` that searches for text containing `rm`.

What still gets past all six:

- `rm` in a heredoc or here-string that a shell reads, such as `bash <<EOF`
- `rm` in a `bash -c` string when it comes right after a line break, `;` or `(`, or has a path, such as `bash -c '/bin/rm foo'`
- `eval` and `trap` strings
- less common wrappers, such as `fd -x`, `coproc` and `env -S`
- a path inside `find -exec`, such as `find . -exec /bin/rm {} +`
- deletes that don't use `rm`, such as `find -delete` and `git clean`

Those commands still ask for approval if your settings would normally ask. In a mode that doesn't ask, nothing here stops them, so keep your work committed.

If you have the plugin, add the rules first. The plugin blocks all 104 of those `rm` commands, so if Claude runs without approval prompts, keep it alongside the rules. Otherwise, run `/plugin uninstall enforce-trash@falcon-skills`.

### The plugin

A best-effort guard against accidental `rm` in the Bash and Monitor tools. When a command would run `rm`, it is denied before it executes and Claude is told to use `trash`, so a deletion stays recoverable. It is not a sandbox.

### What it does

- Reads the command the way a shell would: quotes (including `$'...'`), comments, line continuations, heredocs, `$(...)`, backticks, `${...}` and `$((...))`, nested up to 32 levels. It also knows that words in a `case` pattern, an array or a `[[ ]]` test aren't commands.
- Checks the command word of every simple command, after keywords such as `do` and `then`, assignments such as `FOO=1`, and wrappers with their options such as `sudo -u root`, `env -i`, `nice -n 5` and `timeout 5`. Any path ending in `/rm` counts, and so do quoted forms such as `'rm'`.
- Follows commands run by other commands: `xargs` with its options, `find -exec`, `-execdir`, `-ok` and `-okdir`, `fd -x`, `flock`, `watch`, `sh -c` and `bash -lc` strings, `eval`, `trap`, and a heredoc or here-string that a shell reads.
- Leaves `rm` alone where it is only text: quoted strings, comments, heredoc bodies written to a file, commit messages, `git rm`, `docker rm`, and words that merely contain "rm".
- Denies with the blocked command quoted back and a reminder that `trash` takes the paths only, with no `-r` or `-f`.
- If the guard itself fails, or a command is too large or nested too deeply to analyze, it denies the call only when the text contains the word `rm`.

### Usage

Nothing to run. Once installed, it applies to every Bash and Monitor call in the session. You need a `trash` command on your PATH: macOS 15 and later ship one. On macOS 14 and earlier, and on Linux, install one such as `trash-cli`.

### When to use it

- You let Claude run shell commands without approval prompts and want accidental deletions to be reversible. Keep the permission rules on as well.
- Otherwise, use the permission rules instead.

### Limitations

- **It only works in Claude Code.** Codex and Antigravity install it without an error, but `rm` still runs there.
- It reads the command text, so anything decided at run time gets through: a command word from a variable or substitution (`$RM foo`, `$(which rm) foo`), aliases and functions, and scripts that call `rm` from a file.
- Some ways of running a command aren't followed: `su -c`, `parallel` and `ssh`, and a script that reaches a shell through `echo '...' | sh`, `sudo -s`, a parenthesized shell (`cat <<EOF | (sh)`) or a pipe followed by a line break.
- Deletes that don't use `rm` get through, such as `find -delete`, `git clean`, `rsync --delete`, `unlink`, and `python -c "os.remove(...)"`.
- It covers the Bash and Monitor tools only.
- It is a function-hook plugin (`hooks/register.ts`), so it needs a Claude Code build that loads hook modules. It was tested on Claude Code 2.1.356. Its tests run with `claude plugin test plugins/enforce-trash`. The detector's cases also run without Claude Code, on Node 24: `node --test plugins/enforce-trash/hooks/test_detect.mjs`.


## time-tick

Gives Claude a clock. The current time arrives with every prompt, and again every couple of minutes while a long turn of tool calls is running.

### What it does

- On each prompt, adds `Current time: Friday 2026-12-18 14:39 PST` to Claude's context.
- During a turn, adds the same line after a batch of tool calls, whether or not they succeeded, at most once every two minutes. The main conversation and each subagent keep their own timer. Without this, Claude's sense of time is frozen at the moment you sent the prompt, however long the turn runs.
- Stays out of the way: no output between ticks, and it always exits 0.

### Usage

Nothing to run. Set `TIME_TICK_INTERVAL` (whole seconds, default 120) to change how often the in-turn tick fires. Any other value falls back to 120.

### When to use it

- Claude tells you what time it is, how long something took, or what to do "this afternoon", and gets it wrong.
- You run long unattended turns and want timestamps in what Claude writes down.

### Limitations

- It reports the machine's local time and zone. It does not know your calendar.
- The in-turn tick fires only after tool calls, so a turn that is pure text generation gets no update.
- The in-turn tick uses the `PostToolBatch` hook event, so it needs a Claude Code version that has it. It was tested on 2.1.358. Without that event, the time still arrives with every prompt.


## wrap-up-nudge

Tells Claude when you are working late, so it can mention a stopping point. It fires inside a late-night window, at most once an hour.

### What it does

- On a prompt sent between 22:00 and 06:00 local time, adds a line to Claude's context saying it is late.
- Uses a stronger line after midnight.
- Fires once an hour per session, not on every prompt.

### Usage

Nothing to run. To move the window, set `WRAP_UP_START` and `WRAP_UP_END` to hours from 0 to 23 (defaults 22 and 6). Any other value falls back to the default. The window can cross midnight or not. Set both to the same hour and the nudge never fires.

### When to use it

- You lose track of time in long sessions and want a second voice to notice.

### Limitations

- It only adds context. Whether and how Claude brings it up depends on Claude and on your other instructions.
- It knows the clock, not how long you have been working. A session that starts at 23:00 gets nudged on its first prompt.
- It also fires on prompts you didn't type, such as loop iterations, scheduled tasks and background agents reporting back. An overnight run can be told you're working late while you're asleep, and that uses up the hour, so your next prompt may get no nudge.


## session-activity-monitor

Counts what Claude does in a session and nudges it when the counts say it is going in circles. The checks are code, because "don't thrash" written as a prompt rule is the kind of rule a model stops following deep into a long session.

### What it does

- **Write thrash**: the same file written 6 times, then 12. Claude is told the count, and that one consolidated edit often replaces several small ones.
- **Search cascade**: 20 searches, then 40. A search is a Glob or Grep call, or a Bash command that runs `grep`, `rg`, `find` or similar as its own step, since most installs have no Glob or Grep tool. Claude is told that broad patterns beat narrow ones, then that a subagent can take over. A subagent is told it may have enough to report back.
- **Subagent sprawl**: 10 subagents spawned. Claude is told that fewer, broader ones need less coordination.
- **Large session**: the transcript passes 6 MB. Claude is told that notes saved to a file survive compaction.
- The main conversation and each subagent have their own write and search counts, so the nudge reaches whoever earned it. Subagents spawned are counted for the whole session, and the transcript nudge goes only to the main conversation.
- Each nudge fires once per threshold, as context after the tool call. Nothing is blocked.

### Usage

Nothing to run. Thresholds are environment variables: `ACTIVITY_WRITES_WARN` (6), `ACTIVITY_WRITES_STOP` (12), `ACTIVITY_SEARCH_WARN` (20), `ACTIVITY_SEARCH_STOP` (40), `ACTIVITY_SUBAGENTS_WARN` (10), and `ACTIVITY_TRANSCRIPT_MB` (6). 0 turns a nudge off, and a value that isn't a number falls back to the default. Keep each `WARN` below its `STOP`: if they are equal, only the first message is sent.

### When to use it

- You run long or unattended sessions and find them stuck rewriting one file or searching for something they already found.

### Limitations

- It counts calls, it does not judge them. Twelve edits to one file can be legitimate, so the nudge is advice, not a stop.
- Counts last the whole session. Edits to one file spread over a day of separate tasks add up.
- The size of the transcript does not show how full the context is, because the file keeps growing after a compaction.
- A Bash command counts as one search however many it runs, and a search after a pipe, such as `ls | grep foo`, is not counted.
- On Windows, calls that run in parallel can be missed.
- Only tool calls that succeed are counted. A failed edit changed nothing, but repeated failing searches go unnoticed.
- Counts are kept in the temp directory and do not carry across sessions. If they can't be saved, there are no nudges.
- Needs `python3` on the PATH.


## unslop-talk

Checks each of Claude's replies for AI writing tells and tells Claude about them on your next prompt. The chat counterpart to unslop-code.

### What it does

- After a reply, matches it against a pattern list: em dashes, sycophantic openers, "delve" and its relatives, significance inflation, vague attribution, stacked hedges, "not just X but Y", filler phrases, and more.
- Runs two checks a regex cannot: three or more short sentences in a row, and a stock dramatic closing line such as "That changes everything."
- Ignores code fences, inline code and quoted (`>`) lines.
- On your next prompt, hands Claude the list of what it tripped, each with its usual fix, so the following reply can drop the habit.
- Sends at most one note every five minutes per session.

### Usage

Nothing to run. The feedback is one turn late on purpose: blocking a reply to have it rewritten would cost more than the habit does.

The bundled list is `hooks/patterns.json`. To use your own, copy it to `~/.claude/unslop-talk-patterns.json` and edit that copy, or point `UNSLOP_TALK_PATTERNS` at any file of the same form, such as one you share with other tools. Your list replaces the bundled one, including the two built-in checks, which are its `staccato` and `mic-drop` entries. `UNSLOP_TALK_THROTTLE` sets the seconds between notes (default 300). A value that isn't a number falls back to the default.

### When to use it

- Claude's replies to you read like a press release and telling it once did not stick.

### Limitations

- The patterns are opinions. Some, like the em dash rule, are style choices, so trim the list to taste.
- Regexes have no judgment. A literal use of a flagged word gets flagged too.
- It corrects the next reply, not the one that tripped it.
- Prompts you didn't type (loop iterations, scheduled tasks, background agents reporting back) also collect the note, so your own next prompt may get none.
- Needs `python3` on the PATH.


## Plugin layout

Every plugin in this marketplace follows the same shape:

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
the model matches on to decide whether to invoke the skill, and a block scalar quietly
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
`.py` tests. Function-hook module tests (`*.test.ts`) need the Claude Code CLI and run
locally with `claude plugin test plugins/<name>`.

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

### Checking it

```
python3 scripts/validate_structure.py
```

Exits non-zero and names each violation. It runs on every PR via
[.github/workflows/validate.yml](.github/workflows/validate.yml). Stdlib only, so there is
nothing to install.

## License

MIT. See [LICENSE](LICENSE).
