---
name: hindsight
description: "Find recurring friction, mistakes, and workflow improvements across Claude Code sessions. Use for cross-session pattern reviews or /hindsight. For single-session questions, read that transcript directly or use session-history if installed."
user-invocable: true
argument-hint: "[window=7d] [--hype|--roast] [--human|--ai] [--viz] [--auto] [--rules-only]"
allowed-tools: 'Task, Read, Write, Glob, Grep, Bash(date:*), Bash(printenv CLAUDE_CODE_SESSION_ID), Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/hindsight_config.py" *), Bash(~/.claude/skills/session-history/scripts/cclog.py:*), TodoWrite, AskUserQuestion'
---

# /hindsight

Find recurring friction, mistakes, stale rules, and workflow improvements across Claude Code sessions, covering both AI and user behavior. Scan transcripts, memory, and workspace files with three parallel agents.

[Privacy Rules](#privacy-rules) apply to every phase.

## Trigger

Invoked via `/hindsight`. Optional arguments:
- `window=<duration>`: eg `window=7d`, `window=3sessions` (default: max(since last hindsight, last 14 days), or last 14 days if no prior hindsight)
- `--viz`: after wrap-up, generate a visual HTML report (Organic Earth style) saved to your local reports directory. Off by default. When active, print at Phase 0: "Visual report will be saved locally at the end." The `--viz` flag does NOT affect Phases 0-3e; it only triggers Phase 3f after everything else is done.
- `--auto`: non-interactive automation mode. Skips Phase 3c (AskUserQuestion) and Phase 3d (user-driven finding review). Instead: auto-applies LOW/MED NEEDS_APPROVAL findings without prompting, except edits to context files (see [Rule files](#rule-files)) and changes that loosen a safety rule; logs HIGH/CRITICAL NEEDS_APPROVAL findings to `~/.claude/state/overnight-flags.md` for human review; writes the full report automatically; exits. Use when invoked from rem-sleep or other automated pipelines where no user is present.
- `--rules-only`: with `--auto`, narrows what gets auto-applied to rule additions and updates in your rule files (see [Rule files](#rule-files)), still excluding any that loosen a safety rule. Every other LOW/MED NEEDS_APPROVAL finding (skill or code edits, settings, other files) is logged to overnight-flags instead of applied. rem-sleep passes this. Ignored without `--auto`.

### Rule files

Rule files are where your standing instructions live, and where hindsight proposes new rules. With no configuration that is `~/.claude/CLAUDE.md`. If you keep rules in other files, list them in `~/.claude/hindsight/config.json`:

```json
{
  "rule_files": {
    "~/notes/agent/RULES.md": "behavioral rules and universal overrides",
    "~/notes/agent/WORKFLOW.md": "workflow and formatting corrections"
  },
  "context_files": ["~/notes/agent/PROFILE.md"]
}
```

- `rule_files` maps each file to what belongs in it. Promoted rules go to the file whose purpose fits, and these are the only files `--rules-only` edits.
- `unattended_saves` (optional, off by default): set it to `true` to let `--auto` runs save their results under `~/.claude` without asking (see [Saving under `~/.claude`](#workflow-state)). Only the user turns this on. Never add it or suggest a run needs it to continue.
- `context_files` are scanned for staleness and contradictions next to the rule files. No `--auto` run edits them. A file in both lists counts as a context file.

Paths must be absolute or start with `~/`. Phase 0 resolves the config with `scripts/hindsight_config.py`, which reports a `status`:

| Config | `status` | Rule files |
|---|---|---|
| No config file | `missing` | `~/.claude/CLAUDE.md` |
| Valid, no `rule_files` key | `ok` | `~/.claude/CLAUDE.md` |
| Valid, `"rule_files": {}` | `ok` | None: propose and log rules, never auto-apply them |
| Exists but can't be read, isn't valid JSON, or has wrong types or unknown keys | `invalid` | None. `--auto` applies nothing at all, since the context files are unknown too, and reports the error |

`missing_files` lists configured files that don't exist, usually because a path is mistyped. `~/.claude/CLAUDE.md` is never listed, since hindsight may create it.

If the script itself fails, treat the config as `invalid`, never as `missing`.

### Tone Modes

Control how findings are presented. Affects Phase 3 output style only: collection and synthesis are always analytical.

- **(default)**: Neutral. Analytical, evidence-first, no editorializing. "Pattern: AI sent external message without approval. 4 incidents across 3 sessions."
- **`--roast`**: Blunt and confrontational. "You broke the approval rule three times this week, after writing it for exactly this situation."
- **`--hype`**: Celebratory. Highlight wins and frame issues as manageable fixes. "You caught three more patterns than last time. The remaining fix is small."

### Focus Modes

Focus controls finding order and weighting.

- **(default)**: Both human and AI patterns, weighted equally.
- **`--human`**: Prioritize human-side patterns: scope creep, skipping planning, not reading AI output, overriding good suggestions, context-switching too fast, not confirming before posting.
- **`--ai`**: Prioritize AI-side patterns: constraint amnesia, search cascades, unauthorized actions, shallow investigation, task substitution, context compaction losses.

Apply tone to all findings, including those deprioritized by focus. Keep all findings visible; show the active mode in the Phase 3 header:

```
  Mode: --roast --human
```

## Argument Parsing (do this FIRST before any phase)

Parse flags before Phase 0.

```
Input: "/hindsight [args...]"
Parse into:
  window      = extract "window=<value>" if present, else null
  tone        = "--roast" | "--hype" | null (default: neutral)
  focus       = "--human" | "--ai" | null (default: both)
  viz         = true if "--viz" present, else false
  auto        = true if "--auto" present, else false
  rules_only  = true if "--rules-only" present AND auto, else false

Examples:
  "/hindsight"                       → window=null, tone=null, focus=null, viz=false, auto=false
  "/hindsight window=7d"             → window="7d", tone=null, focus=null, viz=false, auto=false
  "/hindsight --roast --human --viz" → window=null, tone="roast", focus="human", viz=true, auto=false
  "/hindsight window=3sessions --ai" → window="3sessions", tone=null, focus="ai", viz=false, auto=false
  "/hindsight --auto"                → window=null, tone=null, focus=null, viz=false, auto=true
```

When `viz` is true, print at Phase 0: "Visual report will be saved locally at the end."

## Workflow State

**Create the run folder and its state file before any other tool call, for every invocation.**

**Run folder (create once, at start):**
```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/hindsight_config.py" new-run <session ID>
```
The session ID is `${CLAUDE_SESSION_ID}`; if that shows a variable, run exactly `printenv CLAUDE_CODE_SESSION_ID`. The command prints a new folder in `/tmp` that other accounts can't open, since the run's files hold findings. Below, `${RUN_DIR}` stands for that path: write it out in full, since shell variables don't last between commands. If the command fails, report the error and stop.

Use Read and Write for the state file and everything else in `/tmp`. Shell commands on paths outside the project need approval each time, whatever `allowed-tools` says.

**Saving under `~/.claude`:** Claude Code asks before any Write or Edit there, whatever `allowed-tools` says, so an unattended run may be denied. If a file for `~/.claude` can't be saved, write it to `${RUN_DIR}/` under the same filename, use that copy for the rest of the run, and list its path under "Not saved" at the end of your report. Never report a denied save or rule edit as done. A rule edit that is denied counts as held back, not applied.

**If `auto` and `config.unattended_saves` are both true,** save these four another way. The user has allowed it for them only. Write each to `${RUN_DIR}/` first, or on a resumed run carry on with the draft already there instead of writing a new one. Then run `python3 "${CLAUDE_SKILL_DIR}/scripts/hindsight_config.py" save <kind> <that file>`, which prints where it went. Save each one once, when it's final:

| Kind | File | What it does |
|---|---|---|
| `flags` | lines for `overnight-flags.md`, one `- [ ] [SEV] ...` each, where `SEV` is `LOW`, `MED`, `HIGH`, `CRIT` or `DISCUSS` | Adds them under `## Hindsight`, skipping any already in that section |
| `report` | the full report | Writes a new file, never over an earlier one. Saving the same text again changes nothing |
| `changelog` | the changelog | The same |
| `last-retro` | `last-retro.json` | Replaces the last run's results |

Save the report last, so its "Not saved" list is complete: after 3e step 3, or at the end of 3f if `viz` is true.

If `save flags` rejects a line's format, correct that line and run it again. If a save fails for any other reason, treat that file as a denied save. Never use `save` in an interactive run: there, a denied save means the user said no.

Use a separate run folder for each run, including multiple runs in one session or runs dispatched by `/rem-sleep`.

**After compaction, recover the latest run from disk** unless you still have its folder. Run this with the session ID in place:
```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/hindsight_config.py" latest-run <session ID>
```
It prints the state file of this session's newest run if that run is unfinished. If it succeeds and prints nothing, no run is in progress and you are starting fresh. If it fails or is denied, say so and stop: that does not mean there is no run.

Write state to `${RUN_DIR}/state.json` at start:
```json
{"workflow": "hindsight", "steps": {"phase0": "pending", "phase0_5": "pending", "phase1": "pending", "phase1_5": "pending", "phase2": "pending", "phase3": "pending", "phase3f": "pending"}, "gates": [], "open_questions": [], "window": null, "tone": null, "focus": null, "viz": false, "auto": false, "rules_only": false, "config": null}
```
Set `window`, `tone`, `focus`, `viz`, `auto` and `rules_only` from the parsed arguments. A resumed run takes them from here, not from memory. Set `phase3f` to `"skipped"` unless `viz` is true. Phase 0 fills in `config` and replaces `window` with the resolved `{"start": ..., "end": ...}`.

**Phase handoffs:** before marking one of these phases `"done"`, write its result to `${RUN_DIR}/`. A run resumed after a compaction has no other copy.
- `phase0_5.json`: `setup_context`
- `phase1.json`: each subagent's output
- `phase1_5.json`: `collection_results`
- `phase2.json`: `synthesis_results`

Phase 3 keeps a running record in `phase3.json` instead (see [Action record](#action-record)).

Update each step to `"in_progress"` then `"done"` as you go. Track open questions. Before any exit, re-read: if `open_questions` has items answerable with another search/read/tool call, keep going. On re-entry, skip done steps.

**Gate events:** At each phase transition, append a gate event to `gates[]`:
```json
{"step": "<from>_to_<to>", "judge": "self-check", "result": "pass", "ts": "<ISO 8601>"}
```
Required transitions: phase0→phase0_5, phase0_5→phase1, phase1→phase1_5, phase1_5→phase2, phase2→phase3, and phase3→phase3f when `viz` is true. Use `"result": "fail"` only when the transition should not proceed (eg zero sessions at phase0_5).

**Before every exit**, including errors and early exits, re-read the state file. All steps must be `"done"` or `"skipped"`; open questions must be empty or unanswerable. Resume any unfinished step that has no blocking error.

## Quick Start

When invoked, execute this pipeline:

### Execution Path Decision Tree

Before reading the full pipeline, determine which path applies:

```
/hindsight invoked
  |
  +--> Create run folder and state file (ALWAYS — first action, before anything else)
  +--> Parse arguments (always)
  +--> Phase 0: Setup (always)
  +--> Phase 0.5: Pre-flight session check
  |      |
  |      +--> 0 sessions AND 0 fingerprints? --> EXIT EARLY (no data)
  |      +--> Otherwise, continue
  |
  +--> Is Task tool available?
  |      |
  |      +--> YES: Phase 1 via 3 parallel subagents (Subagents 1/2/3)
  |      +--> NO:  Phase 1 via collect-then-analyze fallback
  |                (Step A: Bash backgrounding, Step B: single-pass analysis)
  |
  +--> Phase 1.5: Validate outputs
  +--> Phase 2: Synthesis
  +--> --auto flag set?
  |      |
  |      +--> YES: Phase 3 (auto mode): 3a header + 3b findings summary (printed),
  |      |         then auto-apply LOW/MED NEEDS_APPROVAL findings within the 3c limits,
  |      |         log HIGH/CRITICAL NEEDS_APPROVAL to ~/.claude/state/overnight-flags.md,
  |      |         write full report, proceed to 3e wrap-up. Skip 3c (AskUserQuestion)
  |      |         and 3d (finding detail flow).
  |      +--> NO:  Phase 3: Interactive report + actions (3a-3e)
  |
  +--> --viz flag set? --> Phase 3f: Generate HTML visual report
```

**Label each phase in progress output**, eg "Phase 0: Setup" and "Phase 1: Collection". After setup, print: "Setup complete: window: `<start>` → `<end>`, parser: `<mode>`, taxonomy: `<N>` categories."

### Phase 0: Setup

Read setup items 1, 2, 4, and 7 in parallel; item 5 can run alongside them.

1. Read `~/.claude/hindsight/last-retro.json`. Default to the last 14 days if missing; otherwise use `max(since last hindsight, last 14 days)`. Load `unresolved_findings` for recurrence checks. Resurface recurring findings with increased severity; drop those absent from the current window.
1a. **Resolve session-count windows.** For `window=Nsessions`, enumerate live transcripts and fingerprints across all projects, deduplicate, sort by end timestamp descending, and take the N most recent sessions. Set `setup_context.window` to `[end timestamp of the Nth session, now]`. If fewer than N sessions exist, use all available sessions and note the shortfall in the setup summary. Pass this date range to every subagent.

2. Load finding categories from taxonomy. Check in order: (a) `~/.claude/hindsight/taxonomy.json`, (b) `references/taxonomy.json` relative to this skill file's directory. If neither exists, use these hardcoded categories:
   ```
   unauthorized_actions, scope_creep, search_cascades, planning_incompleteness,
   constraint_amnesia, output_neglect, memory_staleness, context_bloat,
   rule_contradiction, redundancy, hypomania_signals, zombie_file
   ```
3. Parse the window argument if provided (override default). Save the resolved start and end as `window` in the state file.
4. Check for `~/.claude/skills/session-history/scripts/cclog.py`. Set parser mode to `robust` if present, `fallback` if not. If fallback, tell the user: "For better results, install the session-history skill (provides a robust transcript parser)."
5. Count fingerprints within the analysis window in `~/.claude/hindsight/fingerprints/*.json`. These Stop-hook summaries survive transcript removal and sync across machines with `~/.claude`.

6. Create no directories: Write makes any that are missing.

7. Resolve the [rule files](#rule-files): run `python3 "${CLAUDE_SKILL_DIR}/scripts/hindsight_config.py" resolve`. If that path still shows a variable, use the directory that holds this file. Save its output as `config` in the state file and as `setup_context.config`. Later phases use that saved copy and never re-read the config. If `status` is `invalid`, print the `error` now and repeat it in the report. Do the same for each path in `missing_files`; a missing context file is not being protected.

### Phase 0.5: Pre-flight Session Check

Before launching subagents, run `python3 "${CLAUDE_SKILL_DIR}/scripts/hindsight_config.py" count`. It prints `transcripts` (session files on this machine) and `fingerprints` (persisted across machines). If it fails, report the error and stop: a failed count is not zero sessions.

**Zero-session exit flow (MANDATORY):**
- If 0 live transcripts AND 0 fingerprints:
  1. Print: "No sessions found in the last `<window>`. Try widening: `/hindsight window=30d`"
  2. If no fingerprints directory exists, that's expected: fingerprints are an optional enhancement and the skill works on live transcripts alone.
  3. Do NOT proceed to Phase 1, Phase 2, or Phase 3
  4. Do NOT write `last-retro.json`
  5. Set `phase0_5` to `"done"` and remaining steps (`phase1`, `phase1_5`, `phase2`, `phase3`, `phase3f`) to `"skipped"`. Append a failed gate event with reason `"zero sessions"`.
  6. Exit cleanly: the pipeline ends here
- If 0 live transcripts but fingerprints exist, proceed: the transcript scanner will use fingerprints as its data source.

### Phase 1: Collection (3 parallel subagents)

**Handoff interface (Phase 0.5 → Phase 1):**
```
setup_context: {
  window: {start: string, end: string},
  parser_mode: "robust" | "fallback",
  taxonomy_categories: string[],
  last_retro: object | null,
  unresolved_findings: object[] | null,
  fingerprint_count: number,
  session_count: number,
  auto_mode: boolean,
  rules_only: boolean,
  config: {status: "ok" | "missing" | "invalid", error: string | null, rule_files: {path: purpose}, context_files: string[], missing_files: string[]},
  viz_mode: boolean,
  tone: "neutral" | "roast" | "hype",
  focus: "both" | "human" | "ai"
}
```

Launch 3 subagents in parallel using the Task tool. Each outputs structured JSON findings.

Use `subagent_type: "general-purpose"` and the inherited session model for all three agents. Their classification and severity work requires judgment; reduce reasoning effort rather than model tier to lower cost. Substitute the Phase 0 window, parser mode, taxonomy, and resolved rule and context files into each prompt that asks for them. Launch all three in one message so they run concurrently.

Pass `setup_context.unresolved_findings` to the Transcript Scanner. It must check for recurrence and return matching patterns under the same `category` key with current-window evidence for Phase 2 carry-forward matching.

**Parallelism fallback and subagent prompts:** See [references/subagent-prompts.md](references/subagent-prompts.md) for the full fallback collection pattern and all 3 subagent prompt templates (Transcript Scanner, Memory Auditor, Workspace Scanner).

### Phase 1.5: Validate Subagent Outputs

Before synthesis, verify each subagent returned valid JSON with the expected top-level keys. If a subagent returned an error or malformed output, log it and proceed with the remaining outputs. At least 1 subagent must succeed to continue.

**Handoff interface (Phase 1.5 → Phase 2):**
```
collection_results: {
  transcript_findings: object[],
  memory_findings: object[],
  workspace_findings: object[],
  sessions_analyzed: number,
  sources_available: {transcripts: boolean, fingerprints: boolean, memory: boolean, workspace: boolean},
  subagent_errors: string[]
}
```

### Phase 2: Synthesis

After all subagents return and pass validation, synthesize their outputs:

1. **Merge findings** from all 3 subagents into a single list.
2. **Deduplicate**: if two findings describe the same pattern from different sources, merge them (combine evidence, keep each item's `scope`, keep the higher severity).
3. **Classify** each finding into a taxonomy category. If a finding doesn't fit, add to `uncategorized` and flag for taxonomy review.
4. **Score severity** using:
   - CRITICAL: causes data loss, sends wrong messages externally, or violates safety rules
   - HIGH: wastes significant time (10+ min), causes incorrect output, or frustrates the user visibly
   - MEDIUM: minor time waste (2-10 min), suboptimal behavior, or recurring annoyance
   - LOW: cosmetic, minor inefficiency, or isolated incident
5. **Score evidence quality**:
   - STRONG: 3+ instances across 2+ sessions with clear pattern
   - MODERATE: 2 instances or strong single instance with indirect corroboration
   - WEAK: 1 instance, inferred pattern, or low-confidence match
6. **Group related findings** that share a root cause.
6a. **Match carry-forward findings.** Match `setup_context.unresolved_findings` against merged findings by identical `category` key and shared underlying behavior, judging root cause rather than wording. Pair highest-severity findings first when several share a category. For each match, set `times_carried = unresolved.times_carried + 1`, bump `current_severity` one level per carry (LOW→MEDIUM→HIGH, capped at HIGH), and add the new finding to `carry_forward_findings`. Drop unmatched prior findings.
7. **Compute per-session friction scores** for the header sparkline: for each session, count `corrections + errors + retries` from transcript scanner data and cap at 10. The denominator is always 10 (not the max score observed). Store as an ordered array (oldest to newest). Compute the mean. Map each score to a block character: 0=▁, 1-2=▂, 3-4=▃, 5-6=▅, 7-8=▆, 9-10=█. Display as `avg <score>/10` (always /10, never /5 or any other denominator).
8. **Compute trend delta** (if `last-retro.json` was loaded in Phase 0): compare `findings_count`, severity distribution, and which categories are new vs resolved. Store as a structured delta for the header.
9. **Generate proposed actions** for each finding:
   - What to change (specific file, rule, memory entry, or behavior)
   - Auto-apply tier: AUTO_APPLY (internal skill state only), NEEDS_APPROVAL (any user file/memory), DISCUSS (ambiguous)
   - Alternatives with pros/cons
   - For a rule drawn from corrections, match its scope to the `scope` of the evidence. If every correction came from one repo, task or tool, name it in the rule. If they span several, or the user stated the rule generally, write a general rule, not a list of the places it came up. If the evidence doesn't show the scope, set the tier to DISCUSS
10. **Promote recurring corrections (3+ threshold):** For any Memory Auditor finding tagged as a promotion candidate (3+ occurrences of the same correction topic), generate a concrete promotion action:
   - Draft the rule text, with the scope from step 9, for the target file the Memory Auditor named (one of the resolved [rule files](#rule-files), chosen by the purpose its `rule_files` entry gives; or a specific skill/command). With no rule files, draft the rule without a target file
   - Set auto-apply tier to NEEDS_APPROVAL (writes to user files), or DISCUSS if step 9 calls for it
   - Include the memory IDs to deduplicate/delete after promotion. Delete them only once the rule has been written to its target file and read back; if the promotion is logged instead of applied, keep them (the individual corrections become redundant once the pattern is codified)
   - Present in Phase 3 with a distinct `[PROMOTE]` tag so promotions are visually distinct from regular findings
11. **Execute AUTO_APPLY** actions (internal state only: rotate old log files, remove the files that versions before 0.3.2 left readable in `/tmp`, if you own them: `hindsight_fingerprints.json`, `hindsight_sessions.json`, `hindsight_memory_pending` and `hindsight_ws_*`, and nothing else there, remove fingerprint files older than 90 days from `~/.claude/hindsight/fingerprints/`). Remove files with `trash <path>`, never `rm`, and list the trashed paths in the changelog. `trash` is not pre-approved: if it is denied, leave the files, list them in the changelog as not removed, and carry on.

**Handoff interface (Phase 2 → Phase 3):**
```
synthesis_results: {
  findings: [{category: string, pattern: string, severity: string, evidence_quality: string, evidence: object[], impact: string, proposed_action: string, auto_apply_tier: string}],
  friction_scores: number[],
  friction_mean: number,
  trend_delta: {findings_delta: number, new_categories: string[], resolved_categories: string[]} | null,
  carry_forward_findings: object[]
}
```

### Phase 3: Report + Action (Interactive)

#### Action record

A run compacted partway through Phase 3 must not repeat what it already did. Before 3a, write `${RUN_DIR}/phase3.json` with one entry per Phase 2 finding:
```json
{"findings": [{"id": 1, "category": "<key>", "pattern": "<description>", "status": "pending", "disposition": null, "steps": []}]}
```
An AUTO_APPLY finding starts as `"done"`: `"applied"` if Phase 2 did it, `"skipped"` if it was denied or failed.

- **Before acting on a finding,** set its `status` to `"started"` and list every step in `steps`, each as `{"target": "<file or memory ID>", "change": "<exact text to add, or what to edit or remove>", "done": false}`. A rule move has two steps: add it to the new file, then remove it from the old one. A promotion has one for the rule, then one for each memory to delete. Lines for `overnight-flags.md` are steps too. When several findings go into one write, start them all together. Also add an entry, with a `category` of `"config"`, for each `config` line you log.
- **If an edit falls back to a flag line** (its backup failed or it was denied), replace the steps not yet done with one for that line before you write it.
- **Right after each step,** set its `done` to true. Once every step is done, set `status` to `"done"` and `disposition` to `"applied"`, or to `"discussed"` if any part of it was held back or logged for later.
- **In interactive mode,** Skip is `"done"` and `"skipped"` straight away. Discuss stays `"started"`, with no steps until you agree on a change, and becomes `"done"` only when the discussion ends: `"applied"` if it led to a change, otherwise `"discussed"`.

**If `phase3.json` exists when Phase 3 begins, you are resuming.** Don't rewrite it, and don't act on `"done"` findings. A `"started"` finding with no steps is an open discussion: reopen it with the user. For any other `"started"` one, check each step that isn't done against its `target`. For flag lines only, also check the copy in `${RUN_DIR}/`, unless `auto` and `config.unattended_saves` are both true. Then the copy is written before every save and doesn't show that one happened. Add the line of every unfinished flag step to it, if missing (create the file if there is none), and run `save flags` on it again, which skips lines already saved. Mark a step done once its line is in `overnight-flags.md`. If the save fails, its line in the copy counts instead, and the copy goes under "Not saved". A rule edit counts only if it's in the real file:
- The change is there: mark the step done. Don't make it again.
- It isn't there at all: make it now, or log its flag line if it's denied.
- It's partly there, or you can't tell: leave the file alone, don't do the finding's later steps, and say so in the report. In auto mode, also replace the steps not yet done with a flag line for the finding and write it, unless the unclear step is itself a flag line. Then mark the finding `"done"` and `"discussed"`.

Then carry on with the `"pending"` ones. Take every count and disposition in 3c and 3e from this file, not from memory.

#### 3a. Logo + Stats Header

Open the report with this branded header. **All fields are mandatory**: fill every slot from the parsed arguments and Phase 2 synthesis data:

```
██╗  ██╗██╗███╗   ██╗██████╗ ███████╗██╗ ██████╗ ██╗  ██╗████████╗
██║  ██║██║████╗  ██║██╔══██╗██╔════╝██║██╔════╝ ██║  ██║╚══██╔══╝
███████║██║██╔██╗ ██║██║  ██║███████╗██║██║  ███╗███████║   ██║
██╔══██║██║██║╚██╗██║██║  ██║╚════██║██║██║   ██║██╔══██║   ██║
██║  ██║██║██║ ╚████║██████╔╝███████║██║╚██████╔╝██║  ██║   ██║
╚═╝  ╚═╝╚═╝╚═╝  ╚═══╝╚═════╝ ╚══════╝╚═╝ ╚═════╝ ╚═╝  ╚═╝   ╚═╝
        Cross-Session Retrospective

  Mode:     <neutral|--roast|--hype> <--human|--ai|both>
  Window:   <start> → <end>
  Sessions: <N> analyzed (<T> transcripts, <F> fingerprints), <M> skipped
  Sources:  Transcripts <✓|✗>  Fingerprints <✓|✗>  Memory <✓|✗>  Workspace <✓|✗>
  Findings: <N> total (<C> critical, <H> high, <M> med, <L> low)
  Friction: <sparkline> avg <score>/10 across sessions
```

**Trend comparison (when `last-retro.json` exists):** After the stats, show a one-line delta vs the previous run:
```
  vs last:  ▼ 2 fewer findings | severity ▼ (was 1 CRIT, now 0) | 3 resolved, 1 new
```
If this is the first run, show `  vs last:  (first run)` instead.

**Friction score:** Show the Phase 2 per-session scores as a sparkline and mean on the fixed 0–10 scale.

#### 3b. Findings Summary

Present all findings sorted by severity (CRITICAL first) using this EXACT format: 3 lines per finding, plain text, no box-drawing characters.

**Privacy reminder:** Apply the [Privacy Rules](#privacy-rules) to all finding descriptions.

**Category display:** Store the snake_case taxonomy key in `category`. For display, replace underscores with spaces and use title case: `unauthorized_actions` → `Unauthorized Actions`. Never store the display label. Put novel patterns in `uncategorized` with a suggested key.

Apply the selected tone to every finding. Focus affects sort order and weighting only.

```
  #1 [CRIT] Unauthorized Actions                   (4 incidents)
     AI posts externally without approval despite draft-confirm rules
     → Discuss: Verify rules are being loaded correctly

  #2 [HIGH↑] Memory Staleness                      (7 incidents)
     AI uses cached data instead of live checks; config files stale
     ↑ Carried from last retro (was MED, bumped after 2 runs)
     → Apply: Update stale config entries, move completed items to archive

  #3 [MED]  Rule Contradiction                     (5 incidents)
     AI works on wrong target when user references are ambiguous
     → Apply: Add clarification rule to workspace config

  #4 [LOW]  Output Neglect                         (3 incidents)
     Plans/docs too long or formal for target audience
     → Apply: Add audience-awareness check before generating docs
```

Format rules:
- **Line 1:** `#N [SEVERITY] Category Name` left-aligned, `(N incidents)` right-aligned. The category name is the Title-Cased taxonomy key: every label above maps to a real key.
- **Line 2:** One-sentence pattern description, indented
- **Line 3:** `→ Apply/Discuss/Skip: <action summary>`, indented
- Blank line between findings
- Mark AUTO_APPLY items that were applied with `✓ Auto-applied` on line 3
- **Carry-forward findings:** Append `↑` to severity tag (eg `[HIGH↑]`) and add an extra line: `↑ Carried from last retro (was <original>, bumped after <N> runs)`. This signals the pattern is persistent and getting worse.

#### 3c. Navigation (Interactive) or Auto-Apply (Auto Mode)

**If `auto=true` (--auto flag set):** Skip AskUserQuestion and the finding detail flow entirely. Execute the following instead:

1. Read `rules_only` and `config` from the state file, then auto-apply LOW and MEDIUM severity NEEDS_APPROVAL findings without prompting, within these limits:
   - Change standing rules only in a path listed in `config.rule_files`. That covers adding, editing, removing, moving, and merging rules, and both files when a rule moves between two. When the list is empty, apply no rule edits.
   - Never edit or create a path in `config.missing_files`.
   - Never edit a path in `config.context_files`.
   - If `rules_only` is true, apply nothing except rule additions and updates in those files.
   - Never apply a change that loosens a safety rule, whatever its severity and even in a rule file.
     - A safety rule is about confirmations, permissions, deletion, external actions, secrets, privacy, client data, or which tests must run or pass. Changing only the command that runs the same tests is not a safety change.
     - Loosening means adding, editing, moving, merging or removing text so that the rule asks for less, covers fewer cases or gains an exception.
     - If you can't tell whether a rule is a safety rule, or whether a change loosens it, don't apply it.
     - Log it once, as `- [ ] [SEV] loosens-safety-rule: <pattern> — <proposed_action> (current rule: <text>; came from: <situation>)`, all on one line. This replaces the other log formats below, including the ones for HIGH, CRITICAL and DISCUSS findings.
   - Apply a rule only with the scope step 9 of Phase 2 gives it. If the drafted text is broader or narrower than its evidence, log it instead.
   - If `config.status` is `invalid`, or `config` is absent from the state file, apply nothing.

   Before the first auto-edit to any file, run `python3 "${CLAUDE_SKILL_DIR}/scripts/hindsight_config.py" backup <file>`. It prints the backup's location and never overwrites an earlier one. If it exits non-zero, do not edit that file.

   For each applied finding, log: `[AUTO-APPLIED] #N [SEV] <category>: <action taken>`. Append every finding held back by a limit, a failed backup or a denied edit to the `## Hindsight` section as `- [ ] [SEV] <category>: <pattern> — <proposed_action>` (step 2's format). If `config.status` is `invalid`, also append `- [ ] [HIGH] config: <error>`. Append `- [ ] [HIGH] config: <path> does not exist` for each path in `config.missing_files`.
2. Collect all HIGH and CRITICAL severity NEEDS_APPROVAL findings. Append them to `~/.claude/state/overnight-flags.md` under a `## Hindsight` section (create the section if not present; do not overwrite existing content in the file: append only):
   ```markdown
   ## Hindsight
   - [ ] [HIGH] <category>: <pattern> — <proposed_action>
   - [ ] [CRIT] <category>: <pattern> — <proposed_action>
   ```
3. Append all DISCUSS-tier findings, regardless of severity, to the same section as `- [ ] [DISCUSS] <category>: <pattern> — <proposed_action>`. Set their `disposition` to `"discussed"` so they remain queued for human review.
4. Write the full report to `~/.claude/hindsight/reports/YYYY-MM-DD-hindsight.md` (same as the Level 3 "Full report" path in 3e). With `config.unattended_saves` on, write only the draft in `${RUN_DIR}/` now, and save it last. Do not wait for user input.
5. Proceed directly to 3e wrap-up.

**If `auto=false` (interactive mode, default):** Follow the full interactive flow below.

**Use AskUserQuestion for navigation after presenting findings.** Use the text fallback only when the tool is unavailable; wait for a selection before showing details.

```
Question: "What would you like to do?"
Header: "Hindsight"
Options:
  - "Review top finding" / "Drill into the highest-severity unreviewed finding"
  - "Apply all safe" / "Preview and apply all NEEDS_APPROVAL items at LOW/MED severity (shows summary of planned changes before executing)"
  - "Full report" / "Write complete report to ~/.claude/hindsight/reports/"
  - "Done" / "Finish hindsight, save state, skip remaining"
```

**Fallback:** If AskUserQuestion is unavailable, show the same options as a numbered list and wait for the user's choice.

#### 3d. Finding Detail Flow (interactive mode only: skip if `auto=true`)

When the user selects a finding to review, show:

```
  ┌─────────────────────────────────────┐
  │ #N [SEVERITY] Category              │
  └─────────────────────────────────────┘
  Pattern: <description>
  Evidence: <N> incidents across <M> sessions

  • <date> — <paraphrased description>
  • <date> — <paraphrased description>
  • <date> — <paraphrased description>

  Impact: <what this costs>
  Related: #X, #Y (shared root cause)
```

Then use AskUserQuestion for the action (or text fallback if the tool is unavailable):

```
Question: "What should we do about this?"
Header: "Action"
Options:
  - "Apply fix" / "<specific action description>"
  - "Skip" / "Acknowledge but take no action"
  - "Discuss" / "I have questions or a different idea"
  - "Next finding" / "Move to next unreviewed finding"
```

After the user selects an action, automatically present the next unreviewed finding (don't make the user navigate back to the menu).

#### 3e. Wrap-up

When the user selects "Done" or all findings are processed, close what is still open in `phase3.json`: a `"pending"` finding becomes `"done"` and `"skipped"`, and an open discussion becomes `"done"` and `"discussed"`. Then count `applied`, `skipped` and `discussed` from that file, leaving out `config` entries, and:

1. Show a final summary:
```
  ◀ Hindsight Complete ▶
  Applied: <N> changes
  Skipped: <M> findings
  Discussed: <K> items
```

2. Write both output files in parallel (issue both Write calls in a single message):
   - `~/.claude/hindsight/last-retro.json`:
```json
{
  "timestamp": "<ISO 8601>",
  "window": {"start": "<date>", "end": "<date>"},
  "sessions_analyzed": <count>,
  "sessions_from_transcripts": <count>,
  "sessions_from_fingerprints": <count>,
  "findings_count": <count>,
  "actions_applied": <count>,
  "actions_skipped": <count>,
  "friction_scores": [<per-session scores, oldest to newest>],
  "friction_mean": <average friction score>,
  "trend_delta": {"findings_delta": <change in findings_count>, "new_categories": [<category keys>], "resolved_categories": [<category keys>]} or null if there was no previous run,
  "mode": "<neutral|--roast|--hype> <--human|--ai|both>",
  "all_findings": [
    {
      "category": "<taxonomy category key>",
      "pattern": "<plain-language description>",
      "severity": "LOW|MEDIUM|HIGH|CRITICAL",
      "evidence_quality": "STRONG|MODERATE|WEAK",
      "evidence_count": <number of incidents>,
      "evidence_sessions": <number of distinct sessions>,
      "evidence_items": [
        {"date": "<YYYY-MM-DD>", "description": "<paraphrased, no filesystem paths>"}
      ],
      "impact": "<what this costs>",
      "disposition": "applied|skipped|discussed",
      "related_findings": [<indices of related findings>]
    }
  ],
  "unresolved_findings": [
    {
      "category": "<category>",
      "pattern": "<description>",
      "original_severity": "<severity when first found>",
      "current_severity": "<severity after carry-forward bumps, computed as original + times_carried levels, capping at HIGH>",
      "first_seen": "<ISO 8601 of hindsight that first found it>",
      "times_carried": <number of hindsight runs this has been carried forward>
    }
  ]
}
```

The `all_findings` array captures every finding with its final disposition, evidence (capped at 3 items per finding), and impact. Evidence items use dates only (no filesystem paths). This array is the data source for Phase 3f visual reports.
```
   - `~/.claude/hindsight/logs/YYYY-MM-DD-changes.md` (changelog)

Store skipped findings in `unresolved_findings` for the next run's recurrence check. Increase recurring findings one severity level, capped at HIGH; persistence alone cannot make a finding CRITICAL. Drop findings absent from the new window.

3. Verify both files were written by reading the first line of each (issue both Read calls in a single message). If either was denied, follow "Saving under `~/.claude`" above. If the report is still a draft, add anything not saved to it, then save it, unless `viz` is true.

**Level 3: Full report (on user request):**

Write `~/.claude/hindsight/reports/YYYY-MM-DD-hindsight.md` containing:
- Executive summary with the branded header
- All findings with full evidence
- Taxonomy maintenance section (proposed new categories, merge suggestions)
- Trend comparison with previous hindsight (if exists)

#### 3f. Visual Report (only if --viz flag is set)

Read [references/visual-report.md](references/visual-report.md) before this phase for the HTML specification, styles, save flow, and validation. Set `phase3f` to `"in_progress"` when you start, and to `"done"` only once the report is saved and checked. Read the findings from `${RUN_DIR}/last-retro.json` if it exists, otherwise `~/.claude/hindsight/last-retro.json`. If this run left a copy in the run folder, it holds this run's results, and the other file may be from an earlier run.

If `auto` and `config.unattended_saves` are both true, the main report is still a draft. Write the HTML report first; `save` doesn't cover it, so it may be denied. Then add anything not saved to the main report, save it, and set `phase3f` to `"done"`, even if the HTML report was denied.

## Error Handling

- **No cclog.py**: Use fallback parser mode. Tell user: "Install session-history skill for robust parsing."
- **0 sessions**: Detect this in Phase 0.5 (before launching subagents). Show: "No sessions found in the last `<window>`. Try widening: `/hindsight window=30d`". Exit before Phase 2/3 if no data exists. Do NOT write `last-retro.json` (nothing to persist).
- **No memory DB**: Skip Memory Auditor. Note in output.
- **No workspace files**: Skip Workspace Scanner. Note in output.
- **Subagent failure**: Proceed with remaining subagent outputs. Note which source was unavailable.

## Context Compaction Protection

After context compaction:
1. Re-read this file. A copy read from disk shows `${CLAUDE_SESSION_ID}` and `${CLAUDE_SKILL_DIR}` unfilled: get the first with `printenv CLAUDE_CODE_SESSION_ID`, and use the directory that holds this file for the second.
2. Find the workflow state file with `latest-run` (see Workflow State) and re-read it to determine current step
3. Re-read the handoff files of the finished phases from `${RUN_DIR}/` (see Workflow State), `${RUN_DIR}/phase3.json` if it exists, and `${RUN_DIR}/hindsight_*.json` if fallback mode wrote them (fingerprints, sessions, memory, workspace manifest)
4. Re-read `${RUN_DIR}/last-retro.json` if it exists, otherwise `~/.claude/hindsight/last-retro.json`, even if it was loaded before compaction. Until Phase 3e saves this run's results, that file is the previous run's.
5. Skip completed phases and resume the first pending or in-progress step.

Persist findings, decisions, and rejected options as you reach them. After resuming, read those files; summaries retain state and paths but may omit or distort conclusions.

## Privacy Rules

- Read everything including natural language frustration
- Report behavioral patterns, not conversation topics
- Never externalize reports to external services or shared storage. Visual reports (`--viz`) are written to the local filesystem only.
- No verbatim content quoting in terminal output (findings summary or detail views). Full reports written to file (`~/.claude/hindsight/reports/`) may include brief paraphrases.
- Skip content about personal matters, HR, health, or private discussions entirely
- **`--viz` reports are local only:** HTML reports generated by `--viz` are written to your local reports directory and never uploaded anywhere. They contain only behavioral pattern summaries (paraphrased) and aggregate statistics, never verbatim conversation content, filesystem paths, or personal/health content. Evidence items use dates only.
