# Review: v0 graph-reader slices (s01, s02, s06, s08)

Reviewed: `slices/v0-graph.py`, all 8 rendered prompts in `slices/v0-graph_out/_prompts/`, `src/types.ts`,
`schema/node.yaml`, `AGENTS.md`, `reader/AGENTS.md`, `package.json`, `tsconfig.json`, and the parallel-slices
skill (SKILL.md, slice-template.md, runs.md, acp-neon-runbook.md, scripts/slices.py).

Five must-fix items, all one-line wording changes to the tasks file: return-format parse (R1), tool-call ban
(R2), CLI test fixtures (C1), entry-point guard (C2), duplicate-case findings block (C3). Sizes and cost are far
under the baseline.

## Cost and baseline

**Engine.** `scripts/slices.py` is unmodified: `git diff HEAD -- scripts/slices.py` is empty (skill repo HEAD
37aca7e, file last changed in 382295a). The tasks file holds only `REPOS`, `SYSTEM`, `TASKS` and underscore
string constants that build the prompts. It has no imports and no functions, so it counts as data.

**Flags.** The send is `slices acp`, and that subcommand has none of `--effort`, `--max-tokens`, `--rates`,
`--expect-out`, `--baseline` or `--accept-multiple` (`slices.py:960-997`). Those flags belong to `slices send`.
That has three consequences:
- The 2x refusal and the cost screen do not run on this path. The acp dry run prints only bytes and "est in"
  (`slices.py:1000-1034`), so the coordinator has to make the comparison by hand. The table below does it.
- The command sets no flags, so it runs on defaults: `--model gemini-4-neon`, `--thought-level medium`,
  `--timeout 360` (`slices.py:970-982`). Model and thinking level match the baseline (runs.md:14-15). The
  timeout does not: run2 set 1000 s and 1500 s and took 229–494 s per slice (runs.md:15). Pass all three
  explicitly. The skill requires thinking to be set explicitly (SKILL.md:40), and the owner has not confirmed
  the model yet. Suggested: `--model gemini-4-neon --thought-level medium --timeout 900`.
- **Cut-off.** Under ACP there is no `max_tokens`. The only cut-off is the timeout. run2 returned 70.9k out
  whole, so the output cap is at least that.

**Basis for the numbers.** The runner is a subscription, so the real cost is a share of agy's limits. The
baseline rows record no quota percentage (their Cost cell says only "Antigravity Google AI Pro quota"), so
there is no quota baseline to take a multiple of. The table therefore uses tokens, priced at the live
OpenRouter Neon rate the engine's `show` printed ($3 in / $15 out per M, 05:33Z), purely as a common unit.
- **Baseline per slice:** the 2026-11-27 pilot, 36.0k in and 33.5k out = **$0.61**. The run2 range is
  29.9k–47.4k in and 29.8k–70.9k out = $0.54–$1.21.
- **Expected out:** file size estimated from the contract (TS at about 4 bytes per token) plus thinking. The
  only thinking figure in the ledger is the pilot's 21.9k at medium, for a harder 36k-in edit-list task. "Exp
  out" uses about 12k thinking; "upper" uses 22k.

| Slice | Tokens in (engine) | Expected out (file + thinking) | Upper out | Est. cost (upper) | Baseline per slice | Multiple (upper) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| s01-node | 2.1k | 14.5k (2.5k + 12k) | 24.5k | $0.22 ($0.37) | $0.61 | 0.36x (0.61x) |
| s01-node-test | 2.7k | 15.5k (3.5k + 12k) | 25.5k | $0.24 ($0.39) | $0.61 | 0.39x (0.64x) |
| s02-graph | 1.7k | 14.0k (2.0k + 12k) | 24.0k | $0.22 ($0.37) | $0.61 | 0.35x (0.60x) |
| s02-graph-test | 2.2k | 15.0k (3.0k + 12k) | 25.0k | $0.23 ($0.38) | $0.61 | 0.38x (0.62x) |
| s06-frontier | 1.4k | 12.6k (0.6k + 12k) | 22.6k | $0.19 ($0.34) | $0.61 | 0.32x (0.56x) |
| s06-frontier-test | 1.9k | 14.0k (2.0k + 12k) | 24.0k | $0.22 ($0.37) | $0.61 | 0.35x (0.60x) |
| s08-cli | 2.0k | 13.8k (1.8k + 12k) | 23.8k | $0.21 ($0.36) | $0.61 | 0.35x (0.59x) |
| s08-cli-test | 2.6k | 15.5k (3.5k + 12k) | 25.5k | $0.24 ($0.39) | $0.61 | 0.39x (0.64x) |
| **Batch (8)** | **16.7k** | **115k** | **195k** | **$1.77 ($2.97)** | $4.88 (8 × $0.61) | **0.36x (0.61x)** |

- **Input.** The largest slice is 2.7k against the baseline's largest of 47.4k, about 0.06x. No slice comes
  near 2x, so there is nothing to cut.
- **Batch.** Against the whole run2 batch (4 slices, about $2.2–$4.8 notional), this batch is 0.4–1.3x.
- **Wrong baseline on `show`.** `slices show ... --baseline 0.17` printed 1.8x per slice. That 0.17 is the
  pre-11-22 OpenRouter ceiling (runs.md:5), not the acp baseline. Do not quote the 1.8x.
- **Output fit.** No slice should be cut off by tokens: the upper 26k is far under the 70.9k known to return
  whole. The risk is the timeout. Expected out is about 13–26k, at run2's pace of roughly 130–150 tokens/s, so
  about 100–200 s. That is under 360 s, but 8 slices at once is twice the largest acp batch on record and the
  pace under contention has not been measured. Use `--timeout 900`.
- **Concurrency is untested.** All 8 run at once (`ThreadPoolExecutor`, max 16, `slices.py:1279-1295`). Each
  one opens agy's usage panel before and after its send to read the quota (`slices.py:1377-1378, 1453`), so
  there will be 16 panel readings, 8 at a time. That has not been tried; a failed reading only drops that
  slice's quota figure.
- **Pilot.** Rule 7 does not require one if the owner confirms neon/medium, because runner, model, thinking and
  context policy all match the baseline. I still recommend piloting **s06-frontier** alone (the smallest
  slice, about 0.3x of one baseline slice) for two reasons:
  - The return parse is strict (R1) and this is the first whole-file TypeScript return on this runner.
  - The model is unconfirmed. If the owner picks another model, the pilot becomes required.

## Problems by slice

### All slices (shared text)

**R1. The return format, as rendered, invites a reply the engine cannot parse. Must fix before sending.**
- **Where:** `_RETURN` (`v0-graph.py:210-216`) renders as the `=== FILE: src/cli.ts ===` line followed by a
  blank line (`s08-cli.md:148-152`). The fence is described only in prose.
- **What the engine accepts:** `FILE_RE` (`slices.py:38-41`) requires the opening fence on the very next line
  and allows only an optional `=== END OF FILE ===` after the closing fence.
- **Test run on the engine's own `split_files`:** `=== FILE ===` then a blank line then the fence → `[]`.
  Trailing prose after the closing fence → `[]`.
- **Consequence:** the slice is marked failed, its file is unstaged, and the quota is spent. The raw return is
  still kept in `_returns/<id>.md`, so the code can be recovered by hand.
- **Fix:** show the exact shape in the prompt: the FILE line, then ```` ```ts```` on the next line, the file,
  the closing fence, and "nothing before the FILE line or after the closing fence".

**R2. SYSTEM does not forbid tool use, and the runner fails any slice that uses a tool. Must fix before
sending.**
- **Where:** `v0-graph.py:8-12` says "no repository, no tools". That is a description, not an instruction.
- **Runner behaviour:** it rejects a slice on any `tool_call` or `fs/*` event and unstages its output
  (runbook :59, `slices.py:1484-1486`).
- **Precedent:** the runbook's SYSTEM said outright "do not use tools, do not read or write files, and do not
  run shell commands" (runbook :24), and run2 had 0 tool calls (runs.md:15).
- **Why it matters here:** every prompt names repository paths (`schema/node.yaml`, `./node.ts`), which agy
  may try to open.
- **Fix:** add that sentence to SYSTEM.

**R3. "Ascending" never fixes a comparison. Can be repaired at integration; better fixed now in `_ENV`.**
- **Where:** node.ts fixes plain string comparison for file names (`v0-graph.py:85`). graph, frontier and cli
  say only "ascending".
- **Risk:** an implementation using `localeCompare` and a test using default `sort()` disagree on `B` vs `a`
  and on `a10` vs `a9`.
- **Fix:** add one line to `_ENV`: "ascending means JavaScript's default string order (`a < b`), never
  `localeCompare`."

### s08-cli-test

**C1. The fixtures will produce findings the test does not expect. Must fix before sending.**
- **What the test asserts:** case 1 asserts `Findings: 0` for a diamond (`v0-graph.py:355-356`).
- **What the prompt is missing:** it carries the YAML format (`_NODE_YAML`) but not node.ts's rule that every
  field except `why` is required and an absent field gives `missing_field` (`v0-graph.py:65-75`).
- **Likely failure:** a minimal fixture such as `id`, `title`, `depends_on` will give 3–4 findings per node
  against a correct implementation, so case 1 fails, and cases 2, 3 and 5 too if they count findings.
- **Fix:** add to the test prompt "every key in the format except `why` is required; an absent key is a
  `missing_field` finding, so fixtures that expect no findings must write every key, with `[]` or `''` where
  empty."

### s08-cli

**C2. The entry-point guard fails silently when the path passes through a symlink. Must fix before sending.**
- **Where:** `v0-graph.py:159-161` dictates
  `import.meta.url === pathToFileURL(process.argv[1]).href`.
- **Why it fails:** Node resolves symlinks for the main module, so `import.meta.url` is the real path, but it
  does not resolve `process.argv[1]`.
- **Consequence:** on any checkout reached through a symlink (for example a repo under a linked `~/repos`, or
  a linked temp dir), `npm run gdad` prints nothing and exits 0. That is a silent failure of the core loop,
  against invariant 2 (portable, under 10 minutes to set up).
- **Not reproduced here:** this worktree's path has no symlink in it (`realpath` equals `pwd`).
- **Fix:** compare against `pathToFileURL(fs.realpathSync(process.argv[1])).href`. The implementation slice is
  told to copy the snippet verbatim, so integration will not catch this.

**C3. The findings block for the duplicate case is underspecified. Must fix before sending; one clause.**
- **Where:** the block is defined as "loadNodes findings, then buildGraph findings, then statusFindings"
  (`v0-graph.py:184-185`). With `ok: false` there is no graph, so `statusFindings` cannot be called
  (`v0-graph.py:179-180`).
- **Risk:** an implementation may try to call it, or print only the duplicate findings and drop the loadNodes
  findings. Either breaks the "none is dropped" rule, and the count on the `Findings: N` line differs between
  the two.
- **Fix:** add "in the duplicate case: loadNodes findings then the duplicate_id findings."

**C4. "Eligible now" claims more than v0 knows. Owner decision before sending; changing it later means editing
two files.**
- **What happens:** with `isDone = () => false` (`v0-graph.py:164`), every root prints as "Eligible now", even
  when that work is finished. A human reading the plain output cannot tell the status was never read
  (invariant 8; also invariant 4's rule against presenting unknown progress as known).
- **Why decide now:** the label is pinned and tested ("Eligible now: a", case 1), so changing it after the
  send means repairing both cli.ts and cli.test.ts.
- **Options:** keep the label, or print something like `Eligible now (no status read; every node treated as
  not done): a`.

**C5. The summary node line has no full example. Can be repaired at integration.**
- **Where:** `v0-graph.py:189-191`. "One line per node" suggests the `[depends on: …]` suffix sits on the same
  line, but case 1 asserts exact lines and both slices have to guess the joining spaces.
- **Fix:** add one literal example, such as `"  b  Build b  [depends on: a]"`.

### s01-node

**N1. A key with no value is ambiguous. Owner decision; can be repaired at integration.**
- **The realistic case:** the schema file the owner hand-writes leaves keys like `why:` with nothing after
  them. YAML parses that as `null`.
- **What the contract says:** "present but not a string → wrong_type" (`v0-graph.py:65-68`). So an empty
  `why:` is a `wrong_type` finding, not "absent, no finding". An implementation that checks `== null` instead
  of `=== undefined` treats it as absent. No test decides it.
- **Fix:** pin one rule, for example "a key whose value is null counts as absent".

**N2. The id rule contradicts the general empty-value rule. Can be repaired at integration; cheap to fix now.**
- **Where:** an empty-string id is `missing_field` (`v0-graph.py:61-62`), but "an empty list or empty string is
  present, not missing: no finding" (`v0-graph.py:78`).
- **Fix:** add "except id" to line 78.

**N3. "Ignored" is ambiguous for extra and unknown keys. Can be repaired at integration.**
- **Where:** extra keys on a criterion are "ignored" (`v0-graph.py:74-75`), and unknown node keys are
  "ignored" (`v0-graph.py:76`).
- **Risk:** an implementation that spreads the YAML object keeps the extra keys on the returned value. The
  test rules allow "any other case the contract states explicitly", so the blind test writer may assert a
  `deepEqual` to `{id, criterion}`.
- **Fix:** add "the returned Criterion and Node hold only the typed fields."

**N4. Numbered criteria are all dropped. Owner decision, not a contract defect.**
- **What happens:** `- id: 1` is a YAML number, so the item is `wrong_type` and dropped (`v0-graph.py:72-74`).
  A hand-written list of criteria numbered 1, 2, 3 loses every criterion, with one finding each.
- **Why flag it:** this follows `schema/node.yaml` (`id: string`). It is listed only because it is the most
  likely way a human writes criteria.

**N5. Schema pinning. Owner decision.**
- **What happens:** every key not in the schema gives an `unknown_field` finding (`v0-graph.py:76`).
- **Conflict:** `reader/AGENTS.md:40` warns "The reader must not become the reason the node schema can't
  change. Four field lookups, nothing more." The contract types and reports all seven fields. They are
  findings, not refusals, so no invariant is broken, but every schema addition will show findings until the
  code changes.

### s01-node-test

**T1. Case 8 depends on what yaml 2.9.1 actually rejects. Can be repaired at integration.**
- **Risk:** "Invalid YAML" (`v0-graph.py:256`) is left to the writer. A sample that yaml accepts with only a
  warning makes a correct implementation fail the test.
- **Fix:** give a known-bad literal, such as `node: [unclosed`.

### s06-frontier-test

**F1. Hand-built Graphs may break the Graph type's own ordering promise. Can be repaired at integration; one
line now.**
- **Where:** the test builds Graph values by hand (`v0-graph.py:317-318`). `types.ts:43` promises that
  `nodes` iterates in ascending id order.
- **Risk:** an implementation may rely on that promise. If the test inserts out of order, a correct
  implementation fails cases 1 and 6.
- **Fix:** either tell the test to insert in ascending id order "as the Graph type requires", or tell the
  implementation to sort its output.

### s02-graph, s02-graph-test, s06-frontier

No defect found. I checked every required case against the contract text and each one can be decided from it:
duplicate handling, diamond waves, missing dependency, self dependency without a cycle finding, cycles as SCCs
ordered by smallest id, repeated entries, the transitive helpers, and the exactly-once placement rule.

## Facts

- **Paths and dependencies:**
  - `src/types.ts` exists (committed bc0b62a).
  - `yaml` 2.9.1 exists on npm (`npm view yaml@2.9.1 version` → 2.9.1). `import { parse } from 'yaml'` is
    its real named export.
  - `node:test` provides `describe`, `it` and `after`. Node here is v24.22.1; the contract's floor is 22.
  - With `tsconfig.json` set to NodeNext, `allowImportingTsExtensions` and `noEmit`, the `.ts` import
    extensions are valid.
  - `node_modules` is absent in this worktree, so the coordinator must run `npm install` after adding `yaml`.
- **Coordinator wiring:**
  - **Test script.** It is now `node --import tsx --test model/*.test.ts`. If it is replaced with
    `src/*.test.ts`, `model/gdad.machine.test.ts` leaves `npm test`. Use both globs.
  - **tsconfig.** `include` must add `src/**/*.ts` and keep `model/**/*.ts`.
- **Layer rules:**
  - **The new reader has no local rules file.** `reader/AGENTS.md` places the reader invariants at the site of
    work (invariant 6). The new reader lives in `src/`, which has no such file. The prompts restate the rules
    (`_ENV`), so they hold for the slices, but not for later edits to `src/`. Move or copy
    `reader/AGENTS.md` to `src/` during integration.
  - **There are now two readers.** `reader/gdad.py` calls itself "not approved … old unapproved schema"
    (line 3) and reads `node_id`, `unlocks` and `status`, which the owner's schema has none of. See Split.
- **Authority:** no contract text gives the reader authority over executors or evaluators:
  - the frontier is a list (`v0-graph.py:29, 140`);
  - exit 0 does not depend on findings (`v0-graph.py:174`);
  - nothing writes (`v0-graph.py:23-24`);
  - `done_before_dependency` is a finding only.

  The one hard stop, the duplicate id, is the one `reader/AGENTS.md:19` already justifies. C4 is the only
  place where the output overstates what is known.
- **Effect on the out-of-scope slices (S03, S04, S05, S07, S09):** nothing blocks them. The binary `isDone`
  leaves the question "does provisional work satisfy a dependency?" to S05, which is right. Three things
  will need a decision later:
  - `done_before_dependency` will need renaming or splitting once S05 separates provisional from accepted.
  - `Finding` has no attempt or record reference. S03, S04 and S09 will add one; adding an optional field is
    additive.
  - `FindingKind` is a closed union in `types.ts`; new kinds are a one-line change there.

## Between slices

- **Signatures match.**
  - The CLI's restated signatures for `loadNodes`, `buildGraph`, `frontier` and `statusFindings`
    (`v0-graph.py:166-170`) match the module contracts word for word.
  - The CLI's "throws if dir cannot be read" and "node.file = path.join(dir, name)" match node.ts
    (`v0-graph.py:84-89`).
  - "Depended on by" reads `graph.dependents` as graph.ts defines it.
- **Repeated dependencies agree.** node.ts keeps repeated `depends_on` items, while graph.ts, frontier.ts and
  cli.ts each deduplicate in `depends_on` order. All four say so.
- **The missing-dependency line is consistent.** `file` is the dependent node's file in graph.ts
  (`v0-graph.py:105`), and the CLI example and test case 2 expect the same.
- **Three gaps:**
  - C1: the CLI test lacks node.ts's required-field rule.
  - F1: the Graph ordering promise between `types.ts` and hand-built test Graphs.
  - R3: the sort order is unpinned across graph, frontier and cli.

## Order

- **Every slice can be written now.** The only interface any slice codes against that already exists is
  `src/types.ts`. s08-cli codes against three modules not yet built, but only through function signatures
  that the same coordinator text fixes, and those signatures match. No wire format or runtime emission waits
  on anything.
- **Integration order:** node → graph → frontier → cli. s08-cli-test is end to end: a red CLI test can come
  from any of the four modules. Run it last, after the other three test files pass.

## Split

- **Send together.** The 8 slices are independent enough: one file per slice, a shared `types.ts` that
  already exists, and identical contract text in each implementation/test pair.
- **Merge or drop nothing.** s06-frontier is the least efficient slice (about 12k of thinking for about 50
  lines of code), but merging it into graph.ts would undo a module boundary that S05 will need. Keep it, and
  use it as the pilot.
- **Retire the Python reader.** The batch builds a second reader beside `reader/gdad.py`. That is the "bad
  architecture gets built upon and never destroyed" pattern AGENTS.md warns about. Once `src/` passes, retire
  `reader/gdad.py`, carrying its `AGENTS.md` over to `src/`; deleting it is the owner's call.
- **Before sending:** fix R1, R2, C1, C2 and C3 (each one sentence) and settle C4 with the owner, then re-run
  the dry run. Wording-only changes need no second review under the skill's rule.
