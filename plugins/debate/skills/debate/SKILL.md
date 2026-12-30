---
name: debate
description: 'Spawn N Claude subagents with assigned personas to debate a topic. Each persona writes to a shared scratchpad, reads what others wrote, and responds. Ends with a light summary of key tensions — no convergence, no verdict. Use when you want multiple distinct perspectives on a topic, or want to hear specific viewpoints argue it out. Do NOT use when the user wants one evaluation, a recommendation, or a verdict: this skill never gives one. Trigger on: "debate this", "have X and Y argue about", "get multiple perspectives", "what would X think vs Y", "argue both sides", "steelman and attack this", or any prompt assigning named roles to a discussion.'
user-invocable: true
argument-hint: <topic> [--personas "Persona1, Persona2, Persona3"] [--rounds N] [--auto]
allowed-tools: 'Task, Read, Write, Bash(date:*), Bash(uuidgen:*), Bash(mktemp:*), AskUserQuestion'
---

# Debate

Spawn N personas, have them argue, surface the tensions. No forced resolution.

## Arguments

Parse from `$ARGUMENTS`:
- `--personas "X, Y, Z"` → comma-separated persona names (default: `Advocate, Skeptic, Realist`). Minimum 2 personas required — if only 1 is given, tell the user a debate needs at least two sides and ask for another persona.
- `--rounds N` → number of exchange rounds (default: 2, max: 4). If N > 4, cap at 4 and tell the user. If N < 1, treat as 1.
- `--auto` → non-interactive walkaway mode. The debate already runs autonomously by default (spawn → argue → summary, no user input mid-flow); `--auto` only suppresses the clarifying prompts below so a background run never blocks. With `--auto`: if TOPIC is empty, **exit immediately** with the reason "debate --auto requires a topic argument"; if only 1 persona is given, keep it and add one default that will argue with it (Skeptic, or Advocate if the named persona is already a critic), then tell the user which one you added and why.
- Remaining text (after stripping all recognized flags and their values) → TOPIC

If TOPIC is empty (and not `--auto`), ask the user what they want debated.

Ask every question in this skill through `AskUserQuestion`, not in plain text. A plain-text question ends the turn, and the user's reply clears this skill's tool permissions, so later writes to `/tmp` can be refused.

## Topic and context

Subagents can't see this conversation. Before spawning any, prepare what they need:

- **Topic**: rewrite TOPIC so it makes sense on its own. If it points at something in the conversation ("this", "the plan above"), name that thing. If you can't tell what it points at, ask; with `--auto`, exit with the reason "debate --auto couldn't tell what to debate".
- **Context**: list the facts a persona needs to argue about it: the proposal's key wording, constraints, and numbers. Keep it short and neutral, leave out your own opinion, and mark anything uncertain as uncertain. Leave out passwords, keys, and personal details the argument doesn't need: other accounts on the machine may be able to read the files. If the topic needs no background, leave the Context block out of the prompts.

Give every persona the same topic and context.

## Custom persona handling

When the user provides custom persona names (not the defaults), generate a one-sentence role description for each before spawning subagents. The description should define the persona's argumentative stance toward the topic, matching the format of the default personas above. For example, if the user specifies `"CTO, Junior Dev, Customer"` on a topic about React rewrites:
- **CTO**: argues that a React rewrite has to pay for itself in easier hiring and lower maintenance, set against months of paused roadmap
- **Junior Dev**: argues from daily work in the code: whether React components would be easier to learn and change than what's there now
- **Customer**: argues that a React rewrite is invisible to them unless pages get faster, and that they pay for it in bugs and delayed features

## Default personas

When none are specified, use these three:
- **Advocate**: makes the strongest possible case *for* the topic — assumes it works, highlights upside, defends against objections
- **Skeptic**: makes the strongest possible case *against* — attacks assumptions, finds failure modes, questions the premise
- **Realist**: ignores the argument and focuses on what actually happens in practice — constraints, tradeoffs, what gets built vs. what was planned

These are generic enough to work on any topic. When the user specifies custom personas, use those exactly.

## Scratchpad

The scratchpad is one directory per debate: `/tmp/debate-{timestamp}-{suffix}/`. `{timestamp}` has seconds (`date +%Y%m%d-%H%M%S`) and `{suffix}` is the first eight characters that `uuidgen` prints, in lowercase. Run the command and copy its output: a suffix you make up tends to repeat, and two debates started in the same second would then share a directory. If `uuidgen` isn't available, use what `mktemp -u XXXXXXXX` prints. Choose the path once and use it for the whole run. Don't create the directory: `Write` does that with the first file.

| File | Written by | Read by |
|------|------------|---------|
| `round-{N}-{index}-{slug}.md` | one persona subagent in round N | every persona in later rounds, and the summary |
| `summary.md` | you, at the end | the user |

- `{index}` is the persona's position in the list, starting at 1. It keeps the order and keeps two similar names apart.
- `{slug}` is the persona name in lowercase, with each run of characters outside `a-z` and `0-9` replaced by one hyphen, and hyphens trimmed from the ends. `DevOps/SRE` becomes `devops-sre`. If nothing is left, use `persona`.

Use `Read` and `Write` for these files, not shell commands. Shell access to `/tmp` can need an approval that nobody is there to give.

## Execution

**Outside Claude Code:** if your tool doesn't offer Sonnet, as in Codex or Antigravity, use its default subagent model wherever this says **sonnet**, and go on without asking.

### Round 1: Opening positions (parallel)

Spawn one `general-purpose` subagent per persona simultaneously using **sonnet** model. Other agent types may not have `Write`. Each gets:

```
You are debating as: {Persona Name}
{Persona description}

Topic: {standalone topic}

Context:
{neutral facts, or leave this block out}

Write your opening position on this topic. Be direct and committed — don't hedge, don't steelman the other side, don't acknowledge nuance you don't believe. Argue your position as strongly as possible.

Save your opening statement to: {scratchpad}/round-1-{index}-{slug}.md
Use the Write tool, which creates the directory. Don't use shell commands.

Format:
## {Persona Name} — Opening

[Your position, 200-400 words]
```

### Rounds 2+: Responses (parallel)

For each later round N, spawn one `general-purpose` subagent per persona simultaneously using **sonnet** model. List the files from every earlier round, not only the last one, so nobody loses the opening positions. Each gets:

```
You are debating as: {Persona Name}
{Persona description}

Topic: {standalone topic}

Context:
{neutral facts, or leave this block out}

First read the debate so far, in this order:
{full path of every file from rounds 1 to N-1, one per line, by round and then index}

Now write your response. You can push back on specific points they made, defend your position against their attacks, or sharpen your argument. Stay in character — don't converge, don't be diplomatic, don't find middle ground unless that genuinely IS your position. If anything, the other personas should make you MORE committed to your position, not less. Finding merit in their arguments is a sign of weakness — rebut, don't concede.

Save your response to: {scratchpad}/round-{N}-{index}-{slug}.md
Use the Read and Write tools. Don't use shell commands.

Format:
## {Persona Name} — Round {N}

[Your response, 150-300 words]
```

### Gate after every round

When all of a round's subagents have finished, `Read` each file that round should have produced. If a file is missing or empty but the subagent returned its full statement as a message, save that text unchanged to the expected path. Otherwise that persona failed.

- **At least one file has content:** continue, even if only one persona succeeded. Tell the user who failed, leave the missing files out of later prompts, and still include that persona in the next round. Never make up a statement for a persona that failed.
- **No file has content:** stop. Don't start another round and don't write a summary. Report: "Debate halted: no persona produced output in round {N}." If earlier rounds succeeded, add where their files are.

### Summary

After the last round passes its gate, count the personas that have at least one statement from any round. With fewer than two there is no disagreement to map, so don't write a summary. Report: "Debate ended without a summary: only {Persona Name} produced a statement." and give the scratchpad path.

Otherwise, use the files from every round to write `summary.md`. This is NOT a conclusion or verdict. It maps the terrain of the disagreement.

**For multi-round debates (rounds >= 2):**

```
## Debate Summary: {TOPIC}
**Personas**: {list}
**Rounds**: {N}

### Where they disagreed
[The 2-4 core points of genuine disagreement — what each persona actually argued, specifically]

### What nobody disputed
[Any points that went unchallenged across all personas, if any]

### The sharpest exchange
[The most direct clash in the debate — quote or paraphrase the specific exchange]

### Unresolved tensions
[What remains genuinely in tension after all rounds — don't resolve it, just name it]
```

**For single-round debates (rounds = 1):**

```
## Debate Summary: {TOPIC}
**Personas**: {list}
**Rounds**: 1

### Where they diverged
[The 2-4 core points where personas took different positions in their opening statements]

### What nobody disputed
[Any points that went unchallenged across all personas, if any]

### The sharpest contrast
[The two opening positions furthest apart, and the specific claim that divides them — don't say which is better]

### What a second round would test
[The specific claims or assumptions that would face the hardest pushback if the debate continued]
```

## Output

Print the summary to the conversation. Also give the user the scratchpad directory path, so they can read the full exchange if they want.

## What makes a good debate

The personas should be committed, not diplomatic. If the Skeptic agrees with the Advocate partway through, that's the Skeptic failing their role. Push agents to hold their position and argue harder, not softer, when challenged. The value is in the friction — if everything converges, nothing was learned.
