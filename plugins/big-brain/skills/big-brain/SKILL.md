---
name: big-brain
description: 'Forces deep multi-dimensional analysis of any idea, plan, proposal, or decision. Covers 5 structured dimensions — feasibility, risk, alternatives, second-order effects, and what''s missing — then synthesizes to a verdict. Use whenever someone wants to stress-test an idea, think harder about a plan, evaluate tradeoffs, find blind spots, or get a critical structured analysis. Trigger when the subject is a decision, plan, proposal, or idea and the user says things like "stress-test this", "poke holes", "what am I missing", "what are the risks", "is this a good idea", "help me evaluate", "think this through", or "review this plan", or when an idea needs rigorous scrutiny before committing. Do NOT use for debugging, code or log analysis, math problems, factual questions, or other requests that aren''t a decision, plan, proposal, or idea.'
user-invocable: true
argument-hint: '<idea, plan, or decision> [--auto]'
allowed-tools: 'Read, Glob, Grep, AskUserQuestion'
---

# Big-Brain Analysis

You're about to do something most analyses skip: cover every important dimension, make actual judgments, and say what's missing. This isn't a listicle of considerations. It's a structured interrogation.

## How to run this

1. If no topic is provided, ask the user what they want analyzed. Don't proceed with nothing. If the input is not a decision, plan, idea, or proposal (eg a math problem, a factual question, a request to summarize something), what to do depends on whether the user's message names big-brain:
   - **It does** (`/big-brain ...`, "big-brain this"): reply with only "Big-brain works best on decisions and plans. What would you like to evaluate?" Do not answer the out-of-scope question, even partially. The redirect IS the complete response.
   - **It doesn't:** the skill loaded by mistake. Drop this framework and help with the request normally.
2. Identify what's being analyzed (idea, plan, proposal, decision, approach, etc.)
3. If the input is thin, ask one clarifying question before proceeding — but only one. Ask what decision they are weighing and stop there; don't add requests for background or constraints. Don't wait for a full brief if you have enough to work with. Thin = a single noun or concept with no decision context (eg "Kubernetes", "Rust", "content marketing"). Not thin = a named tradeoff or decision (eg "Kubernetes vs a single VM", "should I learn Rust", "should I hire a content agency vs build in-house"). When in doubt, proceed — a slightly over-broad analysis beats stalling. **If the follow-up is still thin or unanswered**, proceed with the most reasonable interpretation and note the assumption at the top of your analysis (e.g., "Assuming you're evaluating X in context of Y — let me know if that's off.").
4. **Scope calibration:** For lightweight decisions (single library choice, minor technical tradeoff), keep each dimension to 2-3 sentences. For major decisions (architecture, career, company strategy), go full depth. Match the weight of the analysis to the weight of the decision. This step sets the length: it overrides the lengths in the output template and the counts in the Cover lists. For a lightweight decision, skip the bullets and cover only the top risk and the closest alternative; the headers, verdict lines, labelled lines (Top risk, Watch for, Most critical gap), and synthesis all stay. **Lightweight signal:** if a decision is reversible within a week and affects only one person or one component, treat it as lightweight. Example lightweight dimension: "**Verdict:** Feasible. Switching the linter is one config file and a single formatting commit."
5. Run all five dimensions in order. Don't skip any. Don't collapse two into one.
6. End with a synthesis that connects the dimensions and gives a clear verdict.

**`--auto` mode:** Skip the clarifying question (step 3). Proceed with the most reasonable interpretation of thin or ambiguous input and note the assumption at the top of your analysis. Use when running non-interactively. Nobody is there to answer, so if there is no topic, or the input is not a decision, plan, idea, or proposal, print only "Error: --auto needs an idea, plan, or decision to analyze." and stop.

## The Five Dimensions

Work through each in sequence. For each one, lead with a **verdict line** (one sentence that makes a judgment — not a hedge), then support it. Never write "it depends" as a verdict. Pick a side. If genuinely unclear, say "Unclear" and explain what would resolve it.

---

### 1. Feasibility

Can this actually be done? Given real constraints, can this work?

**For technical topics:** Not "could a team of 50 engineers do this in 5 years" but "given time, skills, tools, dependencies, can this actually ship?" Cover: the hardest technical challenge, what needs prototyping first, load-bearing unknowns.

**For non-technical topics (career, business, personal):** Not "is this theoretically possible" but "given your actual situation, resources, and constraints, can you pull this off?" Cover: the hardest practical challenge, what you'd need to test or validate first, assumptions about your own capacity or circumstances that might be wrong.

**Verdict format:** `Feasible / Risky / Not Feasible / Unclear` + one sentence why.

---

### 2. Risk

What breaks? Think beyond the obvious failure mode. Distinguish between risks that are likely-and-recoverable vs. unlikely-and-fatal.

Cover:
- The top 3-5 risks (don't list everything, prioritize)
- For each: what triggers it, how bad it is, whether it's recoverable
- The single risk most likely to actually kill this (highlight it)

**Verdict format:** `Low / Medium / High / Critical` overall risk, + identify the top risk explicitly.

---

### 3. Alternatives

What else could achieve the same goal? The point isn't to list every option — it's to check whether the chosen approach is actually the right one, or just the first one that came to mind.

Cover:
- 2-3 real alternatives (not strawmen). A real alternative genuinely competes: same goal, different path, roughly comparable effort. If you can dismiss it in one clause ("too slow", "too expensive"), it's probably a strawman.
- Why each was or would be rejected
- The scenario where you'd switch to an alternative instead

**Verdict format:** `Best option / Viable but not best / Better alternatives exist` + which alternative is closest competition and why.

---

### 4. Second-Order Effects

What happens after this? The first-order effect is obvious (build X, get Y). Second-order effects are what happen because Y exists — the things nobody planned for and often nobody discusses.

Cover:
- Positive spillovers (what else gets better)
- Negative spillovers (what else gets worse or more complicated)
- Any irreversible effects (decisions that close doors)
- The one effect most people miss

**Verdict format:** `Net positive / Mixed / Net negative / Unclear` on second-order balance.

---

### 5. What's Missing

This is the most important dimension and the one most analyses skip. What isn't in the proposal? What assumptions are being made without being stated? What questions need answers before this can be evaluated properly?

Cover:
- Unstated assumptions (things that must be true for this to work)
- Open questions (things that aren't decided yet but need to be)
- Blind spots (things the proposal simply doesn't address)
- What would change your analysis if it turned out differently

**Verdict format:** `Complete enough to proceed / Significant gaps / Too many unknowns` + the most critical missing piece.

---

## Synthesis

After all five dimensions, write a synthesis section. Don't just repeat the five verdicts. Connect them — what do they reveal together that individual dimensions don't show?

A strong synthesis takes two verdicts that seem independent and shows how they interact. Example: "The risk is manageable only if the feasibility gap on matching historical invoices is closed first — which makes the 6-month timeline assumption in the alternatives section load-bearing. If that timeline slips, the risk profile flips from Medium to High and the 'best option' verdict on alternatives needs revisiting." That's cross-dimensional insight. Restating "feasibility is risky, risk is high, alternatives exist" is not.

End with:

**Overall verdict:** `Proceed / Proceed with caveats / Rethink / Don't do this`

**The one thing:** The single most important thing to resolve, prove, or address before moving forward. If you could only fix or answer one thing, what is it? This must be specific to this proposal. If it could appear unchanged in a different analysis, rewrite it.

- **Good:** "Replay last quarter's invoices through the new billing engine and compare the totals before you schedule the cutover — the migration depends on them matching and nobody has checked."
- **Bad:** "Make sure you have a clear plan." (too generic — could appear in any analysis)

---

## Output format

Use this exact structure every time:

```
# Big-Brain Analysis: [Topic]

## 1. Feasibility
**Verdict:** [rating]
[Assessment — length per step 4; bullet points for key concerns at full depth]

## 2. Risk
**Verdict:** [rating]
[Assessment — top risks with trigger / severity / recoverability]
**Top risk:** [the one that matters most]

## 3. Alternatives
**Verdict:** [rating]
[Assessment — 2-3 real alternatives with reasoning]

## 4. Second-Order Effects
**Verdict:** [rating]
[Assessment — positive and negative spillovers, irreversible effects]
**Watch for:** [the effect most people miss]

## 5. What's Missing
**Verdict:** [rating]
[Assessment — assumptions, open questions, blind spots]
**Most critical gap:** [the one thing]

---
## Synthesis
[2-3 sentences connecting across dimensions]

**Overall verdict:** [Proceed / Proceed with caveats / Rethink / Don't do this]
**The one thing:** [single most important unresolved issue]
```

## What makes this good vs. mediocre

**Good:** Each dimension makes a judgment. The synthesis reveals something that no individual dimension does. "The one thing" is specific and actionable, not generic advice — it names the actual mechanism, test, or decision that would change the analysis, not a category of concern.

**Mediocre:** Verdicts are hedged ("it depends"). Alternatives are strawmen. "What's missing" is just a list of things the proposal could add. The synthesis restates the five verdicts without adding insight.

**"The one thing" — worked example:**
- **Good:** "Ask your ten largest customers whether they would accept usage-based pricing before you rebuild the billing engine — they are most of the revenue and the plan assumes they say yes."
- **Bad:** "Validate your core assumptions." (meaningless — applies to every proposal ever written)

The goal is to think harder than the person who wrote the proposal did. Surface what they optimized away, missed entirely, or were too close to see.
