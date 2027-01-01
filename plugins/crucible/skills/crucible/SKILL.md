---
name: crucible
description: 'Run the Crucible: 3 Flames (models) iteratively on a question until they converge. Slow, thorough, multi-perspective analysis. Do NOT use for quick factual lookups, single-model tasks, or situations where speed matters more than consensus — use a direct Task subagent instead. Do NOT use if Codex and Gemini CLIs are unavailable (crucible degrades to 3-role Claude fallback, which is weaker).'
user-invocable: true
argument-hint: '<question or topic> [--auto]'
allowed-tools: 'Task, Read, Write, Glob, Grep, Bash(codex exec:*), Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/ask_gemini.py" *), Bash(git rev-parse:*), Bash(uuidgen:*), Bash(mktemp:*), AskUserQuestion'
metadata:
  auto: runs unattended. Never prompts; without recorded external consent it runs Claude-only and says so.
---

# crucible

Run Crucible (Claude, Codex, Gemini) on a question, refining with each pass until the perspectives converge or you've exhausted iterations. The diversity comes from different models, not role-playing.

## Arguments

1. If `--auto` is the first or last word of `$ARGUMENTS`, remove it and run unattended. Also run unattended when another skill invokes crucible from its own `--auto` run.
2. What's left is the question. If it's empty, report: "Provide a question or topic, eg `/crucible Should we use Postgres or DynamoDB for this new entity?`" and STOP, before any search or model call.

An unattended run never asks the user anything. In an attended run, ask through `AskUserQuestion`, not in plain text: a plain-text question ends the turn, and the reply clears this skill's tool permissions.

## Which tool is running this

The steps below are written for Claude Code. In Codex or Antigravity, follow them with these changes:

| Running in | Answers through its own subagent | Called through its CLI |
|------------|----------------------------------|------------------------|
| Claude Code | Claude | `codex`, `agy` |
| Codex | Codex | `claude`, `agy` |
| Antigravity | Gemini | `claude`, `codex` |

- **Go by the model this session runs, not only the tool.** Antigravity can also run Claude models. Label your own answer with the family that wrote it, and skip the CLI that would ask the same family again. In Antigravity on a Claude model, that means calling only `codex`, saving your answer as `round-{N}-claude.md`, and reporting "2 of 3 models answered".
- **Each model answers once.** Don't call your own CLI, and never count two answers from the same model family as two models. If you can't start a subagent, write your own answer and save it before you read the others.
- **Claude-only mode is named after the model this session runs:** Codex-only in Codex, Gemini-only in Antigravity on a Gemini model, and still Claude-only in Antigravity on a Claude model. Use the same name in the role labels, eg "Codex (Skeptic)".
- **In the fixed report lines, name the models whose CLIs you called.** In Codex, "Claude-only: Codex and Gemini were unavailable" becomes "Codex-only: Claude and Gemini were unavailable".
- **Sandbox failures:** your sandbox can make a CLI fail even though it works. Treat any error the sandbox could have caused this way: a connection, permission or sign-in error, or a reply that the question file couldn't be read. That reply can come with a success exit code, so never save it as an answer. In an attended run, ask the user to approve running that same command outside the sandbox, and retry it once. In an unattended run, don't leave the sandbox: count the call as failed.
- **Names:** use your own session ID for `${CLAUDE_SESSION_ID}`, the full path of the folder that holds this file for `${CLAUDE_SKILL_DIR}`, and your own tools for `Task`, `Read`, `Write` and `AskUserQuestion`.

## Run directory

Keep each run in its own directory, `/tmp/crucible-${CLAUDE_SESSION_ID}-{suffix}/`, where `{suffix}` is the first eight characters that `uuidgen` prints, in lowercase. Run the command and copy its output: a suffix you make up tends to repeat, and two runs in one session would then share a directory. If `uuidgen` isn't available, use what `mktemp -u XXXXXXXX` prints. Choose the path once and use it for the whole run. Don't create the directory: `Write` does that with the first file.

| File | What it holds |
|------|---------------|
| `question-{N}.md` | the full prompt for round N, written before that round's calls |
| `round-{N}-{model}.md` | one model's answer for round N, unchanged, saved as soon as it arrives. `{model}` is `claude`, `codex` or `gemini`, or the role name in Claude-only mode |

Use `Read` and `Write` for these files, not shell commands.

The files are the only record of progress. Before calling a model, check whether its answer for that round is already saved with content, and use it if so: after context compaction, that avoids paying for the same call twice.

If compaction lost the directory's path, find it again: Glob `/tmp/crucible-${CLAUDE_SESSION_ID}-*/question-1.md` and use the directory whose `question-1.md` matches the current question. If none matches, start a new directory.

## Process

### Context Enrichment

Before consulting crucibles, enrich the question with codebase context. Run **multiple Glob/Grep searches in parallel** (single message, multiple tool calls) to discover relevant files, patterns, and constraints.

**Search strategy**: Extract 3-5 domain keywords from the question and search across multiple file types simultaneously. Don't limit to one extension. For example, if the question mentions "permissions":
- `**/*permission*` + `**/*auth*` + `**/*acl*` + `**/*rbac*` (all in one message)
- Include `*.ts`, `*.tsx`, `*.js`, `*.py`, `*.graphql` patterns if narrowing by type

If the first round returns nothing relevant, try **broader synonyms** or **parent directory listings** before giving up. Note gaps: "Codebase search found no relevant files for X — the question will be framed without local code context."

Formulate a comprehensive, context-rich question from `$ARGUMENTS` combined with the discovered context. Don't just pass the argument through. The formulated question MUST include file paths, code patterns, constraints, and the specific guidance needed. The crucibles don't get the conversation history, so paint the full picture.

Reviewers can't run commands. If the question depends on a diff or other command output, put the relevant parts in the question file.

Leave out passwords, keys, tokens, and personal details, even when a search turns them up. The question goes to outside providers.

### External-model consent (one-time per repo)

The `claude`, `codex` and `agy` (Antigravity) CLIs send the question to Anthropic, OpenAI and Google. Each can also open files itself, anywhere the user's account can read, and what it opens goes to the same provider. Get consent before calling any of them. Consent covers only the providers the question named.

Consent lives outside the repo, in `~/.config/falcon-skills/crucible-consent.json`, so that a repo can't grant it for the people who clone it. Use the full path, not `~`, with `Read` and `Write`. The keys are absolute repo root paths. Get the root with `git rev-parse --show-toplevel`, and use the working directory if that fails:

```json
{"/path/to/app": ["anthropic", "openai", "google"], "/path/to/client-work": false}
```

Check in this order:

1. **The repo root has `.claude/crucible.json` with `"external_models": false`:** run Claude-only. This file is meant to be committed, so the refusal reaches everyone who clones the repo. If the file exists but can't be read or parsed, treat it as a refusal. A repo can refuse but never grant, so ignore `true` there.
2. **The consent file exists but can't be parsed:** run Claude-only and leave the file alone, since saving an answer into it could overwrite the entries for other repos. Tell the user the file needs fixing.
3. **The consent file says `false` for this repo:** run Claude-only.
4. **The consent file has a list for this repo:** call the CLIs whose provider is in it: `claude` needs `anthropic`, `codex` needs `openai`, `agy` needs `google`. Read an older `true` as `["openai", "google"]`, because the question it answered didn't name Anthropic. If a CLI you'd call isn't covered, ask about that provider only in an attended run, eg: "You've allowed crucible to use OpenAI and Google in this repo. It would also send this question, with code context, to Anthropic through the `claude` CLI, which can open any file your account can read and send what it reads. Allow that too?" On a yes, add the provider to the list. On a no, skip that CLI for this run and leave the saved entry as it is. In an unattended run, skip that CLI, count its model as not answering, and say in the report that consent doesn't cover it.
5. **No entry, attended run:** ask once: "Crucible sends this question, with code context from the repo, to Anthropic, OpenAI and Google, through this tool and two CLIs. The CLIs can also open any file your account can read, inside or outside this repo, and send what they read. Allow, or use only this tool? Its own provider still gets the question." Save a yes as `["anthropic", "openai", "google"]` and a no as `false`, under this repo's key, and keep the other entries.
6. **No entry, unattended run:** don't ask and don't save anything. Run Claude-only.

In Codex, Antigravity, or Claude Code without `crucible:reviewer`, add to either consent question: "Here, a no is best effort: reviewers are told not to call other AI tools, but that isn't enforced."

For Claude-only runs, use the Claude-only mode below, whichever CLIs are installed.

### Iteration 1: Initial Consultation (3 Models)

Write the enriched question to `question-1.md`. Then launch all 3 crucibles in **parallel** in a single message: one Task call and two Bash calls. Each crucible is a different model answering the same enriched question independently. The model diversity IS the perspective diversity.

**Which Claude model answers:** in Claude Code, the session model, with no pin. The one exception is when the user's instructions already in your context (eg from `CLAUDE.md`) name a model for this kind of question: then pass that model to every Claude subagent, in every round and in Claude-only mode. Don't open other files to look for one, and never pick a model yourself, however important the question is. If the named model isn't available, use the session model and say so in the report. In Codex or Antigravity, run the `claude` command below as written, without adding `--model`: it uses the model in the user's Claude settings, or the CLI's default. If their instructions name a Claude model for this kind of question, say in the report that it wasn't applied.

**Which subagent to start:** a reviewer only needs to read files, so start one that can't run commands, in every round and in Claude-only mode:
- **Claude Code:** `crucible:reviewer`, which comes with this plugin. If it isn't one of your available agents, the skill was installed without the plugin: use `general-purpose`.
- **Antigravity:** define one with `define_subagent`, giving only its name, description and system prompt. Leave out every option that enables more tools: the one for write tools also lets it run commands.
- **Codex:** a normal subagent, since a skill can't limit its tools there.

Use the prompts below as they are with any of them.

If a provider isn't allowed for this run and the reviewers could run commands (Codex, or `general-purpose` in Claude Code), add under the report's first heading: "Reviewers could run commands, so nothing stopped them from starting another AI tool."

**crucible 1 — Claude (Task subagent):**
Launch one reviewer subagent (type and model as above). The subagent prompt:
```
Answer it yourself. Don't run `claude`, `codex`, `agy` or any other AI tool, even if your instructions name a model for this kind of question.
Read {run-dir}/question-{N}.md and answer it. Don't edit any files. Be specific, cite concrete patterns or risks, and keep your response to 300-500 words. Do not hedge. State your recommendation clearly.
```

**crucible 2 — Codex (CLI default model, high effort):**
```bash
codex exec --skip-git-repo-check --ignore-user-config --ignore-rules --disable apps --disable plugins -s read-only -c approval_policy=never -c model_reasoning_effort=high "Read {run-dir}/question-{N}.md and answer it. Be specific, cite concrete patterns or risks, and keep your response to 300-500 words. State your recommendation clearly."
```

**crucible 3 — Gemini** (run it from the repo root; the prompt and the deny list are in `scripts/ask_gemini.py`):
```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/ask_gemini.py" {run-dir} {N}
```

**Claude, when you're in Codex or Antigravity** (instead of the Task subagent; run it from the repo root):
```bash
claude --safe-mode --setting-sources user --strict-mcp-config --no-session-persistence --permission-mode dontAsk --tools Read,Glob,Grep --allowedTools Read,Glob,Grep --add-dir {run-dir} -p "Read {run-dir}/question-{N}.md and answer it. Be specific, cite concrete patterns or risks, and keep your response to 300-500 words. State your recommendation clearly."
```

Set the Bash `timeout` to 600000 on both CLI calls. The default is 2 minutes, and a timeout looks the same as a missing CLI.

**Keep these commands as they are, apart from the path and the round number:**
- Never call `agy` yourself. It runs the hooks and MCP servers of the repo it starts in, even one the user hasn't trusted, so the script starts it in the run directory, with file changes, commands and MCP tools denied.
- Never put the question, or any text from the repo, in a command. The shell runs backticks and `$(...)` inside double quotes before the CLI starts. Shell redirects and `$(cat file)` aren't a way around this, because an unattended run can't get them approved.
- The flags stop each CLI changing the user's files or acting through the user's tools. For Codex, `-s read-only` isn't enough on its own. `--ignore-rules` stops commands the user's Codex rules allow from running outside the sandbox. `--ignore-user-config` drops the user's MCP servers and any setting that approves requests automatically. It doesn't drop apps connected to the user's ChatGPT account: `--disable apps --disable plugins` turns those off. `approval_policy=never` refuses anything else that asks. For Claude, `--tools` leaves only tools that read, and `--safe-mode` with `--strict-mcp-config` drops the user's hooks, plugins, instructions and MCP servers. `--setting-sources user` drops the repo's own settings, which `--safe-mode` keeps: they can run a command or send the request to another address.

Codex runs its built-in default model, because `--ignore-user-config` also skips the model set in `~/.codex/config.toml`. To pin one, add `-m <model>` to the Codex command.

The Gemini command carries no `--model` flag, so it runs the `agy` default (set in `~/.gemini/antigravity-cli/settings.json` or the Antigravity TUI). To pin a model, add `--model` with a name from `agy models` to the script's command: `agy` exits with an error on a name it no longer lists, which silently drops the Gemini crucible. The default has to be a Gemini model: `agy` can also run Claude models, and that answer would be counted as Gemini's.

All 3 MUST launch in a **single message** (never sequentially).

**Model roster note:** keep the cross-model commands above and `scripts/ask_gemini.py` as the only places these model strings live. A skill that needs a cross-model opinion routes through /crucible (or a dedicated single-model skill such as /codex or /gemini, if you have one); never copy these commands elsewhere.

Keep the "keep your response to 300-500 words" line in every model prompt, copied from the templates above. If you change the wording, change it in `scripts/ask_gemini.py` too, where Gemini's prompt lives: without it the external CLIs return 1000+ word responses that bloat context and slow convergence.

**If a model fails or its CLI is unavailable:** note the failure and go on with the models that answered, as long as at least two did. An `unknown option` error means the CLI is too old for these flags: tell the user to update it, and name the option.
- **Fewer than two answered a round:** if every CLI you called failed in round 1, even if you called only one, switch to Claude-only mode below. Otherwise show the answers that arrived, name each model that failed and its error, and stop without a score or a synthesis. Suggest a rerun, or a Claude-only run if the CLIs stay unavailable.
- **A model that answered an earlier round fails in a later one:** score the round on the models that answered, and put the missing model's last position under Unresolved in the synthesis, so its objection doesn't disappear.

**Claude-only mode (every CLI you called fails in round 1, or there's no consent):** Instead of stopping, use 3 Claude reviewer subagents with different role prompts. This is weaker than genuine model diversity but far better than 1 perspective. Pick 3 roles based on question type:
- **Architecture/design:** Pragmatist, Skeptic, Innovator
- **Code review/bugs:** Correctness Advocate, Performance Expert, Maintainability Champion
- **Strategy/planning:** Optimist, Devil's Advocate, Domain Expert
- **Research/analysis:** Synthesizer, Skeptic, Domain Expert
- **Fallback:** Pragmatist, Skeptic, Domain Expert

Each subagent gets:
```
You are acting as [ROLE]. Read {run-dir}/question-{N}.md and answer it from that perspective.
Answer it yourself. Don't run `claude`, `codex`, `agy` or any other AI tool, even if your instructions name a model for this kind of question.
Don't edit any files. Be specific, cite concrete patterns or risks, and keep your response to 300-500 words.
Do not hedge. State your recommendation clearly.
```
Launch all 3 in parallel (single message, 3 Agent tool calls, subagent type and model as set in Iteration 1). In the synthesis, attribute as "Claude (Pragmatist)", "Claude (Skeptic)", etc. and put the line that fits directly under the report's first heading:
- Every CLI you called failed: "Claude-only: Codex and Gemini were unavailable. The perspectives differ by role, not by model."
- Consent refused: "Claude-only: external models are turned off for this repo. The perspectives differ by role, not by model."
- No consent recorded, unattended: "Claude-only: external-model consent isn't recorded for this repo. The perspectives differ by role, not by model."
- Consent file unreadable: "Claude-only: the consent file couldn't be read. The perspectives differ by role, not by model."

### Convergence Check

Score every round by the models that answered it:

| Score | 3 answered | 2 answered |
|-------|------------|------------|
| CONVERGED | all 3 agree | both agree |
| PARTIAL | 2-1 | 1-1 |
| DIVERGENT | 1-1-1 | not used |

In Claude-only mode, count the 3 roles as 3 models.

State the assessment explicitly: "Convergence score: [CONVERGED / PARTIAL / DIVERGENT] — [vote count] because [reason]." Every score needs a reason, a CONVERGED one included: name what the models agree or disagree on. If only two models answered, add "2 of 3 models answered", so it isn't mistaken for full agreement.

Then take the one next step that fits. This is the only stop rule:

| Score | Rounds 1 and 2 | Round 3 |
|-------|----------------|---------|
| CONVERGED | Synthesis | Synthesis |
| PARTIAL, 2-1 | next round | Synthesis, marked as a split |
| PARTIAL, 1-1 | next round | Divergence Report |
| DIVERGENT | Divergence Report | Divergence Report |

### Divergence Report (no majority)

Report the position of every model that answered, with vote counts:

```markdown
## crucible Divergence Report

The crucibles did not reach consensus after [N] round(s). All positions are presented below without a winner.

### [Model A] Position
[Their recommendation and reasoning]

### [Model B] Position
[Their recommendation and reasoning]

### [Model C] Position
[Their recommendation and reasoning]

### Vote Counts
- [Position X]: [N] vote(s) — [which models]
- [Position Y]: [N] vote(s) — [which models]

Human judgment is required to resolve this divergence.
```

Do NOT synthesize, pick a winner, or make a recommendation. Halt after reporting.

### Rounds 2 and 3: Follow-up (only if PARTIAL)

Write `question-{N}.md` for the new round. Each call starts a new session that remembers nothing, so the file needs all of this:
- The full question from round 1, with its file paths and constraints
- Each model's position from the previous round, labeled by model
- What they already agree on, as settled context
- The specific disagreement to resolve, and any point where an answer was vague

Leave out passwords, keys, tokens, and personal details here too: the answers copied into this file go to every provider.

Launch the models again in parallel with the same commands, then run the convergence check. Most questions converge in 1 or 2 rounds. Never run a fourth.

### Synthesis

After all consultations, produce a structured synthesis. **Every point MUST attribute which model(s) contributed it** (Claude, Codex, Gemini). Anonymous claims like "all crucibles agreed" or "all three" without naming them are not sufficient. This covers the Unresolved section too: name who raised each open question.

Use this template as the report the user sees. Copy the five headings exactly and in this order, starting with `## crucible Consensus`, and don't rename, add or drop any. The topic and the answer go in the text under them, not in a heading. If a section has nothing to report, keep its heading and write "None."

After a 2-1 split in round 3, put "PARTIAL (2-1) after 3 rounds: [model] disagrees." on the line under `## crucible Consensus`, recommend the majority position, and give the dissenting model's strongest argument in full under Unresolved.

```markdown
## crucible Consensus

### Agreed (high confidence)
- [Point] — Claude, Codex, and Gemini all [specific agreement]

### Nuanced (medium confidence)
- [Point] — Claude [position] while Codex [different emphasis]; Gemini [additional nuance]

### Unresolved (needs human judgment)
- [Point] — [Model A] recommends X, [Model B] recommends Y because [reason]

### Recommendation
[Your synthesis with a clear recommendation. Name which model most influenced the final call and why.]
```

## Completion

Print the synthesis to the user in the template above, not a rewritten version of it. The closing paragraph, the last one under `### Recommendation`, should explicitly credit each model's contribution to the final recommendation (eg "Claude provided X, Codex grounded it with Y, Gemini stress-tested with Z").
