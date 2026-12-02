You review code-generation prompts ("slices") before they are sent to a paid model. Read-only: change no file except
your report. Each slice is one tool-less request that sees only its prompt and returns whole files as text.

Read first: the parallel-slices SKILL.md, references/slice-template.md and references/runs.md (the ledger of past runs),
all under /Users/sab-mini/.claude/skills/parallel-slices/.

Check, with file:line evidence:

1. Baseline. Confirm the send uses the skill's scripts/slices.py unmodified (git diff it) with a data-only tasks
   file. Check each flag against the ledger: --effort, --max-tokens, --rates, --expect-out (returned size plus
   thinking), --baseline, and any --accept-multiple. For each slice give tokens in and expected tokens out next to
   the ledger's figures. Flag any slice above 2x the baseline's largest input and name what to cut.
2. Cost. Estimate each slice and the batch from the ledger's real output sizes plus thinking, at the model's current
   rate. State the multiple against the baseline per slice and per batch.
3. Output fit. Expected file size plus thinking against max_tokens. Name every slice likely to be cut off.
4. Facts. Paths, type and field names, functions, imports, packages and crates, layer rules, protocols.
5. Contracts that cannot be implemented as written, contradict themselves, or leave a tested case open.
6. Between slices. Shared types, functions and wire shapes that one slice defines and another uses differently.
7. Order. Any slice written against an interface that is not yet built or wired. Say which slice must go first.
8. Context. Files a slice needs but lacks, and attached material it does not need.
9. Split. One paragraph: are the pieces independent enough to send together; merge, split or drop any?

Report: a "Cost and baseline" table first (slice, tokens in, expected out, estimated cost, baseline per slice,
multiple), then per slice its problems most serious first, each marked "must fix before sending" or "can be repaired
at integration", then "Between slices", "Order" and "Split". No style review.

## Facts for this run

- Repository: /Users/sab-mini/repos/GDAD/.delta/worktrees/2pjvdvx5qs9r/GDAD, branch main. Read its AGENTS.md
  (project invariants) and schema/node.yaml (the node schema).
- Tasks file: slices/v0-foundation.py. Shared contract every slice imports: src/types.ts (written by the coordinator).
- Rendered prompts, exactly as they would be sent: slices/v0-foundation_out/_prompts/*.md (20 files).
- The previous review of the 8-slice version is slices/v0-graph.review.md; its must-fix items were applied. This is a
  re-review of a redesigned and enlarged batch: check everything again, not only the diff.
- Design: ten modules (src/node.ts, graph.ts, frontier.ts, records.ts, journal.ts, status.ts, activity.ts,
  nodewrite.ts, view.ts, cli.ts). Each has an implementation slice and a test slice written blind from the same
  contract text; neither sees the other's return. One file per slice. Check that every test case is decidable from
  the contract text alone, and that an implementation that follows the contract passes it. Check especially that a
  module's contract as quoted inside another slice (cli.ts quotes nine modules; journal.ts quotes records.ts;
  view.ts quotes activity.ts; nodewrite's test imports node.ts) matches that module's own contract exactly.
- Project owner's decisions since the last review (2026-12-01/02), which the contracts must reflect:
  - Nodes are machine-generated, not hand-typed. The reader is strict: no coercion of any value toward what was
    probably meant. A node file with any schema finding is kept (when its id is known), marked malformed, never
    eligible, and still holds back its dependents.
  - Dependencies are relationships between existing nodes: a depends_on id that names no node is a finding and
    otherwise ignored; it holds nothing back.
  - Status is derived from records, never assumed or stored on a node.
  - "Provisional" means not accepted by the project owner.
- Record contracts (journal events, receipts, derived states) in src/types.ts are the coordinator's provisional
  draft, not yet accepted by the owner. Flag anything in them that contradicts the invariants or is
  under-specified; do not redesign them.
- Coordinator-owned wiring, not in any slice: package.json (add `yaml` 2.9.1, test script over src/*.test.ts
  already set, a `gdad` script running `tsx src/cli.ts`). tsconfig.json already includes src/**/*.ts.
- Engine command (dry run already done; nothing sent). The runner is a subscription (agy), so there is no dollar
  bill; cost is the share of agy's weekly and five-hour limits. Model chosen by the owner: gemini-4-neon, thought
  level medium for slices returning about 1k lines or less, high above that.
    python3 /Users/sab-mini/.claude/skills/parallel-slices/scripts/slices.py acp slices/v0-foundation.py --dry-run
  Baseline: the ledger's 2026-11-27 `slices acp` rows (gemini-4-neon, medium thought level).
- The project owner's rules include: nothing may block, gate, or demand anything of an executor or evaluator, and
  nothing may gate a human decision; problems are findings for the human, never repairs. Flag any contract text that
  grants itself authority beyond that.

Write your report to slices/v0-foundation.review.md in the repository. When it is written, end your turn with the
single word DONE on its own line.
