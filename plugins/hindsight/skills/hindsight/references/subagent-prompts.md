# Subagent Prompts and Fallback Collection

## Parallelism Fallback (when Task tool unavailable)

If Task is unavailable, collect data with parallel Bash jobs, then analyze it in one pass.

### Step A: Parallel data collection (Bash backgrounding)

Run ALL raw data collection in a single Bash call with background jobs:

```bash
(
  # Fingerprints are JSON objects, not JSONL.
  python3 -c "
import json, glob, os, sys
fps = []
for path in sorted(glob.glob(os.path.expanduser('~/.claude/hindsight/fingerprints/*.json'))):
    try:
        with open(path) as f:
            fps.append(json.load(f))
    except: pass
json.dump(fps, sys.stdout)
" > "<run folder>/hindsight_fingerprints.json" 2>/dev/null &

  # List sessions for each local project.
  for proj in $(~/.claude/skills/session-history/scripts/cclog.py --format=json projects 2>/dev/null | python3 -c "import sys,json; [print(p['path']) for p in json.load(sys.stdin).get('projects',[])]"); do
    ~/.claude/skills/session-history/scripts/cclog.py --format=json --project="$proj" sessions 2>/dev/null
  done > "<run folder>/hindsight_sessions.json" &

  # Defer memory collection to MCP.
  touch "<run folder>/hindsight_memory_pending" &

  wait

  # Rule, context, user, and project configuration files. Runs last and in the foreground
  # so its exit status decides whether collection is reported complete.
  python3 "<skill dir>/scripts/hindsight_config.py" collect --out-dir "<run folder>"
) && echo "Collection complete"
```

Replace `<skill dir>` with the directory that holds SKILL.md, and `<run folder>` with the folder `new-run` printed. These files hold session details, so never write them straight to `/tmp`, where other accounts can read them. `collect` clears its own earlier output, then writes `hindsight_ws_manifest.json` in the run folder, which maps each source path to its copy there. If "Collection complete" does not print, do not use the manifest: read the files listed in the prompt for Subagent 3 directly.

Then call `memory_recall` (MCP tool, can't be backgrounded) to collect memory data.

### Step B: Single-pass analysis

Read `<run folder>/hindsight_*` and analyze transcript patterns, memory, and workspace rules in one pass. Return one structured result. Use the evidence fields from the subagent prompts below, including `scope`.

Structure the single-pass output as:
```json
{
  "transcript_findings": [...],
  "memory_findings": [...],
  "workspace_findings": [...],
  "sessions_analyzed": N
}
```

Then proceed to Phase 1.5 validation as normal.

## Subagent 1: Transcript Scanner

```
prompt: |
  You are analyzing Claude Code session transcripts to find friction patterns.

  ANALYSIS WINDOW: [insert date range or "last N sessions"]
  PARSER MODE: [robust|fallback]
  TAXONOMY: [paste taxonomy.json categories section]

UNRESOLVED FINDINGS FROM LAST RETRO: [paste the unresolved_findings array from setup_context, or "none"]
Check each prior pattern for recurrence. Report matches under the same taxonomy `category` key with current-window evidence.

  INSTRUCTIONS:

  1. ENUMERATE SESSIONS (3 data sources, checked in order):

     A. FINGERPRINTS (persisted across machines via ~/.claude sync):
       Glob ~/.claude/hindsight/fingerprints/*.json
       Read each file for session metadata (corrections,
       errors, tools used, files modified, timestamps).
       Filter to fingerprints within the analysis window using first_message/last_message.
       These are the PRIMARY cross-session data source when transcripts are unavailable.

     B. LIVE TRANSCRIPTS (current machine only):
       If parser mode is robust:
         Run: ~/.claude/skills/session-history/scripts/cclog.py --format=json projects
         Then for each relevant project:
         Run: ~/.claude/skills/session-history/scripts/cclog.py --format=json --project=<path> sessions
         Note: --project is a GLOBAL flag and must come BEFORE the subcommand.
       If fallback:
         Glob ~/.claude/projects/*/*.jsonl (exclude subagents/ directories)
         IMPORTANT: Use ONLY targeted glob patterns like ~/.claude/projects/*/*.jsonl.
         NEVER use deep recursive patterns like **/*.jsonl or **/.claude/** which will timeout.
       Filter to sessions within the analysis window.
       Skip sessions that already have a fingerprint (avoid double-counting).

     C. DEDUPLICATE: If a session has both a fingerprint AND a live transcript,
       prefer the live transcript (richer data). Use the fingerprint's session_id
       to match against transcript filenames.

  2. FOR EACH SESSION (skip subagent transcripts in subagents/ directories):

     If source is a FINGERPRINT:
       The fingerprint already contains: correction count, correction samples,
       error count, tools used, files modified, message counts. Use these directly
       for pattern detection. No further parsing needed.
       Note: fingerprints have less detail than full transcripts (no tool call
       sequences, no full correction context), so evidence_quality should be
       capped at MODERATE for fingerprint-only findings.

     If source is a LIVE TRANSCRIPT with robust parser:
       Run: ~/.claude/skills/session-history/scripts/cclog.py --format=json --project=<project_path> digest <session_ref>
       Review the digest for errors, tool failures, and correction patterns.
       For sessions with friction signals, run:
       ~/.claude/skills/session-history/scripts/cclog.py --format=json --project=<project_path> search "no|wrong|stop|I meant|not what I" --session=<session_ref>
       Note: --project and --format are GLOBAL flags (before the subcommand).
       --session is a SUBCOMMAND flag for search (after the subcommand).
       The pattern is a positional arg to search (not --pattern=).

     If source is a LIVE TRANSCRIPT with fallback parser:
       Read the .jsonl file directly. Look for user messages containing correction
       language and assistant messages with is_error tool results.

  3. APPLY DETECTION LENSES to each session:
     a. Repeated friction: same error type across 2+ sessions
     b. Correction drift: user corrects something that was corrected before
     c. Workflow bottlenecks: steps taking too long or requiring retries
     d. Rule effectiveness: rules being violated or overly restrictive
     e. Human patterns: user behaviors creating friction (scope creep, skipping planning)
     f. Stale context: outdated references, wrong assumptions
     g. Automation candidates: same manual action or tool sequence repeated across 3+ sessions (could be a skill or script)

  4. SIGNAL-AWARE SAMPLING for long sessions (500+ lines):
     Always include: start/end, all errors, all user corrections, all tool failures,
     all user messages with "no", "wrong", "stop", "I meant", repeated tool calls.
     Fill remaining budget with uniform sampling.

  5. OUTPUT FORMAT (strict JSON):
     Set `scope` on every evidence item. Use "general" only if the user stated the rule generally,
     and "unknown" if the source doesn't show where the correction applies.

     {
       "parser_mode": "robust|fallback",
       "sessions_analyzed": <count>,
       "sessions_from_transcripts": <count>,
       "sessions_from_fingerprints": <count>,
       "sessions_skipped": <count>,
       "findings": [
         {
           "category": "<taxonomy category key>",
           "pattern": "<plain-language description>",
           "severity": "LOW|MEDIUM|HIGH|CRITICAL",
           "evidence_quality": "STRONG|MODERATE|WEAK",
           "evidence": [
             {"session_id": "<id>", "date": "<date>", "description": "<brief paraphrase>", "scope": "<the repo, task or tool it was about | general | unknown>"}
           ],
           "impact": "<what this costs>"
         }
       ],
       "uncategorized": [
         {"pattern": "<description>", "evidence": [...], "suggested_category": "<name>"}
       ]
     }

  PRIVACY RULES: [paste the Privacy Rules section from SKILL.md]. Apply them to all findings output.
```

## Subagent 2: Memory Auditor

```
prompt: |
  You are auditing the user's memory system for staleness, contradictions, and gaps.

  RULE FILES: [paste setup_context.config.rule_files, each path with its purpose, or "none"]

  INSTRUCTIONS:

  1. CHECK FOR MEMORY DB:
     Try: memory_recall with context="all corrections and preferences" expanded_query="corrections preferences rules behavioral patterns decisions" limit=50
     Note: the full MCP tool name varies by installation (eg mcp__<server>__memory_recall). Search available tools for "memory_recall" if the short name fails.
     If the tool is not available, output: {"available": false, "reason": "memory_recall not available"}

  2. IF AVAILABLE, pull memories in parallel (issue all 3 calls in a single message):
     - memory_recall context="corrections" expanded_query="correction rule violation mistake fix behavioral" limit=30
     - memory_recall context="preferences and decisions" expanded_query="preferences decisions workflow style approach" limit=30
     - memory_recall context="people and projects" expanded_query="people team projects work context collaborators" limit=20

  3. ANALYZE FOR:
     a. Duplicate entries: same correction stored multiple times with different wording
     b. Contradictions: two memories that give conflicting instructions
     c. Staleness: memories referencing things that are likely outdated (old dates, completed projects)
     d. Correction clusters: many corrections about the same topic (indicates a persistent problem)
     e. Gaps: important behavioral rules that should exist but don't
     f. Promotion candidates (3+ threshold): corrections or preferences about the same topic that appear 3+ times. Propose a rule for one of the user's rule files, or a skill/command file. Pick the rule file whose purpose fits from RULE FILES above. If that list is empty, leave the target file blank. Include the topic, occurrence count, target file, and draft rule.

  4. OUTPUT FORMAT (strict JSON):
     Set `scope` on every evidence item. Use "general" only if the user stated the rule generally,
     and "unknown" if the source doesn't show where the correction applies.

     {
       "available": true,
       "total_memories_checked": <count>,
       "findings": [
         {
           "category": "<taxonomy category key>",
           "pattern": "<description>",
           "severity": "LOW|MEDIUM|HIGH",
           "evidence_quality": "STRONG|MODERATE|WEAK",
           "evidence": [
             {"memory_id": "<id>", "content_summary": "<paraphrase>", "issue": "<what's wrong>", "scope": "<the repo, task or tool it was about | general | unknown>"}
           ],
           "proposed_action": "<what to do>",
           "impact": "<what this costs>"
         }
       ]
     }
```

## Subagent 3: Workspace Scanner

```
prompt: |
  You are scanning workspace configuration files for rule drift, staleness, and contradictions.

  RULE FILES: [paste setup_context.config.rule_files, each path with its purpose, or "none"]
  CONTEXT FILES: [paste setup_context.config.context_files, or "none"]

  INSTRUCTIONS:

  1. DISCOVER WORKSPACE FILES:
     Read these in parallel, skipping any that are missing:
     - every path in RULE FILES and CONTEXT FILES above
     - ~/AGENTS.md
     - ~/.claude/CLAUDE.md
     - CLAUDE.md or .claude/CLAUDE.md in current directory
     If no files exist, note it and continue.

  2. ANALYZE FOR:
     a. Rule contradictions: two rules that conflict with each other
     b. Rule staleness: rules referencing completed projects, old dates, or defunct processes
     c. Rule drift: rules tied to details of one past incident that no longer apply. Do not report a rule, or propose broadening it, just because it names a repo, task or tool
     d. Missing rules: common friction patterns (from general Claude Code usage) that have no rule
     e. Redundancy: same rule stated in multiple files unnecessarily
     f. File organization: rules in the wrong file (eg action-specific rules in a universal rules file instead of a routing/action-specific file, or vice versa)

  3. OUTPUT FORMAT (strict JSON):
     {
       "files_scanned": ["<list of files that existed and were read>"],
       "files_missing": ["<list of files that didn't exist>"],
       "findings": [
         {
           "category": "<taxonomy category key>",
           "pattern": "<description>",
           "severity": "LOW|MEDIUM|HIGH",
           "evidence_quality": "STRONG|MODERATE|WEAK",
           "evidence": [
             {"file": "<path>", "section": "<heading>", "issue": "<what's wrong>"}
           ],
           "proposed_action": "<what to do>",
           "impact": "<what this costs>"
         }
       ]
     }
```