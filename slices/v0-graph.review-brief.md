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
  (project invariants) and schema/node.yaml (the node schema, hand-written by the project owner).
- Tasks file: slices/v0-graph.py. Shared contract every slice imports: src/types.ts (written by the coordinator).
- Rendered prompts, exactly as they would be sent: slices/v0-graph_out/_prompts/*.md (8 files).
- Design: four modules (src/node.ts, src/graph.ts, src/frontier.ts, src/cli.ts). Each has an implementation slice and
  a test slice written blind from the same contract text; neither sees the other's return. Check that every test
  case is decidable from the contract text alone, and that an implementation that follows the contract passes it.
- Coordinator-owned wiring, not in any slice: package.json (add `yaml` 2.9.1, test script over src/*.test.ts, a
  `gdad` script running `tsx src/cli.ts`) and tsconfig.json include for src/**/*.ts. Current package.json and
  tsconfig.json are in the repo root.
- Engine command (dry run already done; nothing sent). The runner is a subscription, so there is no dollar bill;
  cost is the share of agy's weekly and five-hour limits. The model is not yet confirmed by the project owner:
    python3 /Users/sab-mini/.claude/skills/parallel-slices/scripts/slices.py acp slices/v0-graph.py --dry-run
  Baseline: the ledger's 2026-11-27 `slices acp` rows (gemini-4-neon, medium thought level).
- Out of scope for this batch on purpose: journal, evaluator receipt, status derivation, human decisions and executor
  observation (first-v0-push.md slices S03, S04, S05, S07, S09). Their record contracts are not written yet. Do not
  ask for them here; do flag anything in this batch that would make them harder to add.
- The project owner's rules include: nothing in the reader may block, gate, or demand anything of an executor or
  evaluator; graph problems are findings for the human, never repairs. Flag any contract text that grants itself
  authority beyond that.

Write your report to slices/v0-graph.review.md in the repository.
