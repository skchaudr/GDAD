# Review: v0 foundation slices (20 one-file slices, 10 modules)

Reviewed: `slices/v0-foundation.py`, all 20 rendered prompts in `slices/v0-foundation_out/_prompts/`,
`src/types.ts`, `schema/node.yaml`, `AGENTS.md`, `package.json`, `tsconfig.json`, `docs/context/first-v0-push.md`,
the previous review `slices/v0-graph.review.md`, and the parallel-slices skill (SKILL.md, slice-template.md,
runs.md, review-brief.md, acp-neon-runbook.md, scripts/slices.py).

Checked by running, not only by reading:
- **Prompts are current.** A fresh `slices acp --dry-run --output <scratch>` renders all 20 prompts
  byte-identical to the committed `_prompts/*.md`. `_packets` equals `_prompts`. `slices check` passes.
- **yaml 2.9.1** (installed in a scratch dir):
  - `parse('node: [unclosed')` throws YAMLParseError, as do duplicate keys and multi-document input.
  - `parse('')` gives `null`. Bare `why:` gives `null`. `id: 1` gives a number. `no` and `2026-12-02` stay strings.
  - `stringify` with default options quotes `"1"`, `"true"`, `"null"` and `""`, omits an undefined `why`, and
    ends with `\n`. A node with long, colon, hash and multi-line strings round-trips exactly.
- **The cli.ts entry guard works.** Run under `node --import tsx` from the repo root, it fires both directly
  and through a symlink in `$TMPDIR` (Node 24.22.1).
- **Live rate** for `google/gemini-4-neon` on OpenRouter: $3 in / $15 out per M (reasoning $15).

Six must-fix items:
- one is the engine flags (the timeout);
- three are contract text (C1, T1, A4);
- two need the owner's decision because tests pin them (A1 provisional, A2 attempt supersession).

One more owner decision, A3 (write-side refusals), is also pinned by tests. Cost is far under the baseline per slice. The batch is the largest acp batch yet: 20 slices against 4.

## Cost and baseline

**Engine.** `scripts/slices.py` is unmodified:
- `git diff --quiet HEAD -- skills/parallel-slices` is clean in pi-workflows at HEAD 37aca7e.
- `~/.claude/skills/parallel-slices` links to `~/.agents/skills/parallel-slices`, and `scripts/slices.py`
  resolves into that repo.
- The tasks file holds only `REPOS`, `SYSTEM`, `TASKS`, underscore string constants and two pure helpers that
  build dicts (`v0-foundation.py:547-566`). It has no imports and no I/O, so it is data.

**Flags.** `slices acp` has none of `--effort`, `--max-tokens`, `--rates`, `--expect-out`, `--baseline` or
`--accept-multiple` (`slices.py:960-997`). That has these consequences:
- No cost screen and no 2x refusal on this path. The dry run prints only bytes and "est in"
  (`slices.py:1000-1034`), so the comparison below is by hand.
- The brief's command passes no flags, so it runs on defaults (`slices.py:970-982`):
  - `--model gemini-4-neon` and `--thought-level medium` match the owner's choice and the baseline.
  - `--timeout 360` does not match: the baseline's run2 set 1000 s and 1500 s and took 229–494 s per slice
    (runs.md:15).
- **Must fix before sending:** pass `--model gemini-4-neon --thought-level medium --timeout 900` explicitly.
  - The skill requires thinking to be set explicitly (SKILL.md:40).
  - A timed-out slice spends quota and returns nothing.
  - No slice returns more than about 1k lines (the largest, s08-cli-test, is about 550–600), so the owner's
    rule gives medium for all 20.
- **Cut-off.** ACP has no `max_tokens`, so the only cut-off is the timeout. run2 returned 70.9k out whole
  (runs.md:15).

**Basis for the numbers.** The runner is a subscription, so the real cost is a share of agy's weekly and
five-hour limits. The baseline rows (runs.md:14-15) record no quota percentage, so there is no quota baseline
to take a multiple of. Tokens are priced at the live OpenRouter Neon rate only as a common unit.
- **Baseline per slice:** the 2026-11-27 pilot, 36.0k in and 33.5k out = **$0.61**. run2's range is
  29.9k–47.4k in and 29.8k–70.9k out = $0.54–$1.21 per slice, about $2.2–$4.8 for its 4 slices.
- **Expected out** = file size estimated from each contract (TS at about 10 tokens per line) plus thinking.
  The only thinking figure in the ledger is the pilot's 21.9k at medium, on a harder 36k-in edit-list task.
  "Expected" assumes 12k of thinking; "upper" assumes 22k.

| Slice | Tokens in | Expected out (file + thinking) | Upper out | Est. cost (upper) | Baseline per slice | Multiple (upper) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| s01-node | 3.2k | 14.5k (2.5k + 12k) | 24.5k | $0.23 ($0.38) | $0.61 | 0.37x (0.62x) |
| s01-node-test | 3.8k | 16.0k (4.0k + 12k) | 26.0k | $0.25 ($0.40) | $0.61 | 0.41x (0.66x) |
| s02-graph | 2.9k | 14.0k (2.0k + 12k) | 24.0k | $0.22 ($0.37) | $0.61 | 0.36x (0.60x) |
| s02-graph-test | 3.4k | 15.0k (3.0k + 12k) | 25.0k | $0.24 ($0.39) | $0.61 | 0.39x (0.63x) |
| s06-frontier | 2.6k | 12.6k (0.6k + 12k) | 22.6k | $0.20 ($0.35) | $0.61 | 0.32x (0.57x) |
| s06-frontier-test | 3.1k | 14.5k (2.5k + 12k) | 24.5k | $0.23 ($0.38) | $0.61 | 0.37x (0.62x) |
| s03-records | 3.0k | 14.5k (2.5k + 12k) | 24.5k | $0.23 ($0.38) | $0.61 | 0.37x (0.62x) |
| s03-records-test | 3.5k | 15.5k (3.5k + 12k) | 25.5k | $0.24 ($0.39) | $0.61 | 0.40x (0.64x) |
| s04-journal | 2.9k | 13.2k (1.2k + 12k) | 23.2k | $0.21 ($0.36) | $0.61 | 0.34x (0.58x) |
| s04-journal-test | 3.5k | 14.5k (2.5k + 12k) | 24.5k | $0.23 ($0.38) | $0.61 | 0.37x (0.62x) |
| s05-status | 3.1k | 14.0k (2.0k + 12k) | 24.0k | $0.22 ($0.37) | $0.61 | 0.36x (0.60x) |
| s05-status-test | 3.6k | 16.0k (4.0k + 12k) | 26.0k | $0.25 ($0.40) | $0.61 | 0.41x (0.66x) |
| s09-activity | 2.6k | 12.7k (0.7k + 12k) | 22.7k | $0.20 ($0.35) | $0.61 | 0.32x (0.57x) |
| s09-activity-test | 3.0k | 13.8k (1.8k + 12k) | 23.8k | $0.22 ($0.37) | $0.61 | 0.35x (0.60x) |
| s10-nodewrite | 2.7k | 13.0k (1.0k + 12k) | 23.0k | $0.20 ($0.35) | $0.61 | 0.33x (0.58x) |
| s10-nodewrite-test | 3.2k | 14.2k (2.2k + 12k) | 24.2k | $0.22 ($0.37) | $0.61 | 0.36x (0.61x) |
| s11-view | 3.1k | 13.8k (1.8k + 12k) | 23.8k | $0.22 ($0.37) | $0.61 | 0.35x (0.60x) |
| s11-view-test | 3.6k | 15.5k (3.5k + 12k) | 25.5k | $0.24 ($0.39) | $0.61 | 0.40x (0.64x) |
| s08-cli | 3.8k | 15.5k (3.5k + 12k) | 25.5k | $0.24 ($0.39) | $0.61 | 0.40x (0.65x) |
| s08-cli-test | 4.9k | 18.0k (6.0k + 12k) | 28.0k | $0.28 ($0.43) | $0.61 | 0.47x (0.71x) |
| **Batch (20)** | **65.5k** | **291k** | **491k** | **$4.56 ($7.56)** | $12.20 (20 × $0.61) | **0.37x (0.62x)** |

- **Input.** The largest slice is 4.9k, against the baseline's largest of 47.4k (about 0.10x). No slice comes
  near 2x, so there is nothing to cut. Every slice carries the whole of `src/types.ts` (5.9 KB); all of them
  use it.
- **Batch.** Per slice the batch is cheap. In total it is not small: against the whole run2 batch (4 slices,
  about $2.2–$4.8 notional) it is about **1.0–2.1x expected and 1.6–3.4x upper**. The upper end passes the
  skill's 2x line (SKILL.md:42). The engine cannot enforce that line on this path, so it is the owner's call.
  All 20 draw on one five-hour window.
  - Before sending, save `slices quota --json`.
  - After sending, record `slices quota --run slices/v0-foundation_out` in the ledger (SKILL.md:44).
- **Output fit.** No slice should be cut off by tokens: the upper 28k is far under the 70.9k known to return
  whole. The risk is time. run2's pace was about 130–145 tokens/s, so 13–28k out takes about 90–215 s alone.
  That is under 360 s with little margin, and the pace with 16 slices at once has never been measured. Use
  `--timeout 900` (see Flags).
- **Concurrency is untested at this size.**
  - 20 slices go through a `ThreadPoolExecutor` capped at 16 (`slices.py:1279-1295`), so 16 run at once and
    4 wait.
  - Each slice reads agy's usage panel before and after its send (`slices.py:1377-1378, 1453`): 40 panel
    readings, 16 at a time.
  - The largest acp batch on record is 4. A failed reading only drops that slice's quota figure.
- **Pilot (SKILL.md:43). Recommended: s06-frontier alone (about 0.3x of one baseline slice), then the other
  19.** Model, runner and thinking match the baseline, so rule 7 does not strictly require a pilot. Three
  reasons still apply:
  - The parse is strict. `FILE_RE` requires the FILE line, then the fence on the next line, then nothing after
    the closing fence (`slices.py:38-41`). This is the first whole-file TypeScript return on this runner:
    v0-graph was never sent, and its `_out` has only `_packets`.
  - The pilot shows the real thinking figure, which replaces the 12k/22k guess above.
  - The pilot's quota share, times 20, tells whether one five-hour window holds the batch.

## Problems by slice

### All slices: shared text (`_ENV`, `src/types.ts`) and the record contracts

**A1. "Provisional" contradicts the owner's definition for not-started nodes. Must fix before sending (owner
decision).**
- **Owner's decision:** "Provisional means not accepted by the project owner."
- **Contract:** `provisional = attempts > 0 and state !== 'accepted'` (`v0-foundation.py:293`, `types.ts:144`).
  A not_started node is provisional false.
- **Pinned by:**
  - s05-status-test case 1: "not_started ... provisional false" (`:680`).
  - s11-view-test case 7: "Provisional: no" on a not_started node (`:746-747`). renderDetail prints it for
    every node (`:409`).
- **Consequence:** a human reading `Provisional: no` on a node nobody has worked on reads "accepted".
- **Fix (pick one):** `provisional = state !== 'accepted'` for every node; or keep the field and print the
  Provisional line only when `status.attempt` is set. Either way, edit s05 and s11 and both of their tests
  before sending.

**A2. A new attempt silently reverses a human acceptance. Must fix before sending (owner decision); pinned by
two tests.**
- **Contract:** status follows the latest attempt only; "Events of earlier attempts do not affect the status"
  (`:272-276`).
- **What follows:** `gdad start a` after `accept a` takes a from accepted to running.
  - a's dependents leave the frontier.
  - Any dependent already done gets `done_before_dependency`.
  - Nothing records that an acceptance was superseded.
- **Who can do it:** an executor's `start` is enough. Invariant 1 gives humans authority over "acceptance of
  completed work".
- **Same rule, second effect:** `accept a --attempt a-1` while a-2 is latest is appended and then ignored, with
  no finding.
- **Pinned by:** s05-status-test case 8 (`:691-692`) and s08-cli-test case 11, which runs right after
  case 10's accept (`:774`).
- **Options, not a redesign:**
  - Keep the rule, but give a finding when a later attempt follows an accepted one.
  - Or let an accepted attempt stand until a human decision on a later attempt.

**A3. Write-side refusals gate executors and humans. Owner decision before sending (A3a must be fixed; see
s08-cli C1).** The owner's rule is that nothing may block, gate or demand anything of an executor or
evaluator, or gate a human decision. Every one of these refusals has a reader-side finding that already
covers the same condition:

| Refusal | Where | Reader-side finding for the same thing |
| --- | --- | --- |
| A3a. Duplicate ids or an unreadable nodes dir stop every command, including `result`, `activity`, decisions and `new` | `:485-489` | duplicate_id (the one hard stop, for the graph only) |
| A3b. Record command for an id with no node → exit 2 | `:506, 513` | unknown_node |
| A3c. `--attempt` never started → exit 2 | `:515-516` | orphan_record |
| A3d. `start` with an attempt already started → exit 2 | `:507-509` | bad_record ("started twice") |
| A3e. Decision on a node with no attempt → exit 2: a human cannot defer or abandon a node nobody started | `:514-515`, `types.ts:71` | none: `EventBase` requires `attempt` |
| A3f. `appendEvent` refuses a schema-invalid event | `:237-238` | bad_record |
| A3g. `writeNode` refuses empty or whitespace-only title or scope, a repeated or self `depends_on`, a repeated criterion id, and empty list items | `:336-341` | the reader accepts all of these without a finding, except self_dependency |

- **Recommendation:**
  - Fix A3a (C1 below).
  - Keep A3f, because an invalid line would be evidence nobody can read (invariant 4), and keep the id regex
    in A3g, because the id becomes a file name.
  - Decide the rest with the owner.
- **Pinned by tests:** s08-cli-test case 12 (A3b–A3d) and s10-nodewrite-test case 5 (A3g).
- **Checked, and fine:** `start` on a malformed or ineligible node is allowed; decisions apply in any
  evaluation state (`:284-285`); stuck and dead are labels only; the frontier is "a list for a human"
  (`:161-162`).

**A4. `types.ts` contradicts the status contract on which attempts count. Must fix before sending (two
comments).**
- **The comments:** `types.ts:132` says `attempts` is the "Number of attempt_started events" and `types.ts:134`
  says the latest attempt is "the node's last attempt_started event".
- **The contract** counts only *registered* attempts. A repeated attempt_started is a bad_record and is ignored
  (`:268-273`).
- **Where they diverge:** given `a-1, a-2, a-1 again`, the comment makes a-1 latest, with attempts 3; the
  contract makes a-2 latest, with attempts 2.
- **Why it matters:** every slice sees `types.ts`. s05-status-test case 10 exercises repeated starts, and the
  CLI's default attempt name `<id>-<attempts+1>` depends on the count.
- **Fix:** say "registered" in both comments.

**Record contracts: under-specified or in tension with the invariants. Not blocking; for the owner.**
- **A5. `Decision.by` cannot be attributed.**
  - It is `os.userInfo().username` (`:433, 517`), the same for Sab and for any agent on his account running
    `gdad accept`.
  - So the records cannot show that a human made an acceptance (invariant 1; invariant 4, "attributable").
- **A6. `Activity.pid` has no host.**
  - `pidAlive` checks the local process table (`:320-321`).
  - An executor on another machine or in a container shows as `dead`, or as alive with an unrelated pid.
  - AGENTS.md §2 requires the project to be machine-agnostic.
- **A7. A receipt is not tied to the node definition it judged.**
  - A receipt binds node, attempt and commit (`types.ts:99-111`), but not the acceptance criteria in force.
  - If the node file is edited after a pass, the old receipt still gives `evaluated_pass` and unlocks
    dependents. That is a stale verdict standing in for evaluation (invariant 4, rule 1; invariant 2, rule 1).
- **A8. Findings from `derive` cannot be located.**
  - `readJournal` drops line numbers when it returns events, so unknown_node, orphan_record and
    "started twice" carry no `file` or `line`.
  - A human cannot find the record without reading the journal by hand (invariant 8). Adding a line field
    later is an additive change.
- **A9. Acceptance hides a missing evaluation in the summary.**
  - Decision rule 1 overrides everything (`:284-285`), so an accepted node with no receipt prints just
    `accepted`.
  - That is the human's call, but the summary no longer shows the evaluation was never done (invariant 4,
    rule 2). Detail shows it only by the absent Receipt line.
- **A10. A broken node file releases its dependents.**
  - This follows from two owner decisions as written:
    - A file whose id cannot be read gives no node.
    - A depends_on naming no node "holds nothing back".
  - So a YAML syntax error in `a.yaml` puts a's dependents on the frontier. Confirm that this is intended.

**Shared, can be repaired at integration:**
- **`unreadable` comment.** `types.ts:22` says `unreadable` covers "YAML/JSON did not parse", but a non-JSON
  journal line is `bad_record` (`:231`). The contracts are consistent with each other; only the comment
  disagrees.
- **No local rules file in `src/`.** `src/` has no AGENTS.md with the reader and record rules, which
  invariant 6 calls for at the site of work. The prompts restate them in `_ENV`, so later edits to `src/`
  will not see them. Add one at integration. The previous review raised the same point.

### s08-cli

**C1. The duplicate-id stop and the nodes-dir stop apply to every command. Must fix before sending.**
- **Where:** "Loading (every command)" returns 1 on duplicate ids and 2 on an unreadable nodes directory before
  any command runs (`:485-489`).
- **What breaks:**
  - An executor's `result` or `activity`, and a human's `accept`, `reject`, `defer` or `abandon`, for node x
    are refused because two other files share id y.
  - `new` is refused for an unrelated node.
- **Why it is wrong:**
  - This is A3a. It breaks the owner's rule.
  - It breaks invariant 9: a failure blocks only the operations that depend on it, and "ancillary failures
    remain visible without ... preventing unrelated progress".
  - It loses executor evidence at the moment it is reported.
- **Fix:** stop on duplicates only for `status` and `show`. Record commands and `new` need only the loaded
  nodes (and, for record commands, the journal). Let them write and print the duplicate_id findings.
  s08-cli-test case 15 (status only) still holds.

**C2. The CLI does not handle a throw from `readJournal`, `readReceipts` or `writeNode`. Can be repaired at
integration.**
- **Where:** those three throw on errors other than ENOENT and EEXIST (`:228, 246-247, 355`). The CLI handles
  throws only from `loadNodes` and `appendEvent` (`:485, 518`).
- **What happens:** if `.gdad/journal.jsonl` is a directory or unreadable, main throws. Node's uncaught-error
  exit code is 1, which the contract reserves for duplicate ids (`:482`).
- **Fix:** `gdad: cannot read <path>: <message>`, exit 2.

**C3. Values that start with `-` are usage errors. Can be repaired at integration.**
- **Verified:** with `parseArgs` strict, `--detail -x` throws ERR_PARSE_ARGS_INVALID_OPTION_VALUE.
- **Consequence:** `gdad result a --outcome blocked --detail "-2 tests failing"` exits 2 with the usage line.
  It works only as `--detail=-2 ...`.
- **Fix:** document it, or print the parseArgs message under the usage line.

**C4. Facts check out.**
- The bottom-of-file guard works directly and through a symlink (verified).
- `parseArgs` with `multiple: true` collects repeated `--depends-on`.
- An unknown flag throws ERR_PARSE_ARGS_UNKNOWN_OPTION.
- `deps.now().toISOString()` gives `2026-12-02T10:00:00.000Z`, which passes `isTimestamp`.
- `Number('12x')` gives NaN, which `parseEvent` rejects, so `--pid 12x` exits 2 through `appendEvent`, as the
  contract says.

### s08-cli-test

**T1. The test cannot see the output format it asserts. Must fix before sending.**
- **What the prompt holds:** the CLI contract, which only says "out every line of renderSummary/renderDetail"
  (`:497-499`). The view contract is not in this prompt: `rg 'Depth:' s08-cli-test.md` finds nothing.
- **What the cases ask it to check:**
  - "status prints "Nodes: 0" ... "Findings: 0"" (case 1).
  - `"  a  not_started  ..."` (case 3).
  - "status shows a running" (case 7) and "a evaluated_pass" (case 9).
  - The preface says "Assert whole lines where the contract pins them" (`:793`).
- **Consequence:** the writer has to guess the node-line layout, the Depth block and the `Eligible now:`
  spelling. A guessed exact line fails against a correct implementation.
- **Fix (one of):**
  - Append the summary and detail layout from `_VIEW_CONTRACT` (`:387-421`, about 1.2k tokens) to this
    prompt.
  - Or say "assert only lines a case spells out in full; check node state with
    `lines.some(l => l.startsWith('  a  running  '))`" and give that one line shape.

**T2. Case 9 depends on whether the cases share one project. Can be repaired at integration.**
- **The case:** it asserts "Eligible now: b" (`:770-771`).
- **The catch:** case 6 creates `c --depends-on zz`. If the writer carries one project through cases 3–12 (they
  read as one story: "start a again", case 11), c is also eligible and the correct line is
  `Eligible now: b, c`.
- **Fix:** say each case builds its own project, or drop c from the story.

**T3. Cases 18 and 19 compare the spawned output with `main()` output. Can be repaired at integration.**
- **The catch:** the spawned process uses the real clock and `pidAlive`.
- **Consequence:** if the project has a running node, the `last event <age> ago` text, and possibly
  stuck/dead, differ between the two outputs.
- **Fix:** use a project with no attempts for these two cases.

**Other cases.** I checked every other case against the contract. An implementation that follows the
contract passes cases 1–8 and 10–17, given T1. Cases 4, 6, 7, 10 and 12–15 match the pinned strings exactly:
- `created <path>` = `path.join(root, 'nodes', 'a.yaml')`.
- `gdad: node a already exists (<path>)`.
- `  ! missing_dependency [c, zz] `.
- `Attempt: a-1 (1 total), executor jules`.
- `Decision: accept by sab at 2026-12-02T10:00:00.000Z`.
- `gdad: b has no attempt`.
- `gdad: attempt zz of a was never started`.

### s05-status, s05-status-test

- **A1, A2, A4 (above). Must fix before sending.**
- **Other cases.** Every other case is decidable from the contract:
  - receipt choice by `Date.parse(at)` with array order on ties;
  - decision precedence;
  - orphan and unknown handling;
  - findings order;
  - `isDone`.

### s11-view, s11-view-test

- **A1 (above). Must fix before sending.** The `Provisional:` line on a not_started node.
- **The view's quote of activity.ts matches activity's contract.** `formatAge(ms: number): string`, and the
  examples 45000 → `45s` and 180000 → `3m` agree with activity's rules (`:323-325, 376`).
- **Case 3 is fully decidable.** I derived the whole expected array from the contract alone:
  - `Nodes: 4`, the four node lines with `[depends on: …]`, then `Depth:` and `  1: a`, `  2: b, c`, `  3: d`.
  - `Eligible now: c`.
  - `Active:`, then `  b  b-1  <executor>  writing  last event 45s ago`.
  - `Findings: 1` and its line.

### s10-nodewrite, s10-nodewrite-test

- **A3g (above). Owner decision.** `validateNodeInput` is stricter than the reader. Pinned by case 5.
- **The round trip holds.** yaml 2.9.1's default `stringify` quotes number-like and keyword-like strings, so
  criterion ids `"1"` and `"2"` stay strings, and `parse(stringify(x))` equals x (verified).
- **The quote of node.ts matches.** The test's quote of parseNode (`:720-722`) matches node.ts's surface and
  its malformed rule.
- **Case 2 has a trap for the test writer. Can be repaired at integration.**
  - An input built as `{ ..., why: undefined }` is not `deepStrictEqual` to the node parseNode returns, which
    has no `why` key.
  - Fix: "build the no-why input without a why key".
- **The round-trip sentence is broader than intended. Can be repaired at integration.**
  - It (`:348-349`) holds only for inputs whose criterion ids are non-empty. Read literally, it claims more.
  - Fix: add "for an input validateNodeInput accepts".

### s01-node, s01-node-test

- **One finding or several for a bad criterion item? Can be repaired at integration.**
  - The contract does not say whether an item with a bad `id` *and* a bad `criterion` gives one finding or
    two.
  - It also does not say whether an extra key on an item that is dropped anyway gives `unknown_field`.
  - Case 14 ("several problems") lets the writer pick such a file. Fix: "one wrong_type per dropped item; a
    dropped item's extra keys are not reported".
- **Unknown YAML tags pass without a finding. Can be repaired at integration.**
  - **Verified:** `id: !foo a` parses to `"a"`. yaml prints `[TAG_RESOLVE_FAILED] YAMLWarning` through
    `process.emitWarning` onto stderr. That bypasses the CLI's `err` and is not a finding.
  - That is a gap in the "strict, no coercion" rule. Fix: parse with `parseDocument` and turn `doc.warnings`
    into findings, or pass `logLevel: 'error'` and accept the gap.
- **Case 7 is decidable.** `node: [unclosed` does throw (verified).
- **Other cases.** Every other case (1–6, 8–13, 15, 16) is decidable from the contract and matches the
  owner's decisions:
  - A malformed node is kept when its id is known.
  - Nothing is coerced.
  - Bare `why:` and `title:` are wrong_type.

### s03-records, s03-records-test

- **`isTimestamp` accepts impossible dates. Can be repaired at integration.**
  - **Verified:** `Date.parse('2026-02-30T00:00:00Z')` is a number (V8 rolls it to 2 March), so
    `isTimestamp` passes it.
  - That breaks the strict-records rule; no test covers it.
  - Fix: also require `new Date(v).toISOString()` to start with `v`'s date part.
- **Other cases.** All 11 cases are decidable. `Date.parse('2026-13-40T99:99:99Z')` is NaN (verified), so
  case 1's bad sample is rejected as intended.

### s04-journal, s04-journal-test

- **Throws are not handled by the CLI.** See C2.
- **The quote of records.ts matches.** The three signatures (`:221-225`) are word for word the same as
  records' surface (`:176-179`).
- **Cases 6 and 7 leave the bad fixture to the writer. Can be repaired at integration.**
  - The writer has to make up the invalid event and the invalid receipt.
  - The test prompt does not carry records' rules. It has `types.ts` and the two valid examples (`:672-675`),
    which is enough to break one required key.
  - The risk is low.

### s06-frontier-test

- **Case 1 says "no dependencies". Can be repaired at integration; one word now.**
  - Case 1 expects "exactly the non-malformed nodes with no dependencies" (`:616`).
  - Under the contract, a node whose dependencies are all missing is also on the frontier (`:158-160`), and so
    is case 4's b.
  - Fix: "no dependencies on existing nodes".

### s02-graph, s02-graph-test, s06-frontier, s09-activity, s09-activity-test

- **No defect found.** Every required case is decidable from the contract text:
  - duplicate handling;
  - the diamond layers;
  - a missing dependency in layer 0 or 1;
  - a self dependency without a cycle finding;
  - SCC cycles ordered by smallest id;
  - set semantics for repeated entries;
  - the transitive helpers;
  - placement exactly once;
  - the 90 s boundary (`>`, so exactly 90 s is not stuck);
  - `isAlive` called at most once;
  - the formatAge examples;
  - `pidAlive` on a reaped `spawnSync` child.

## Between slices

- **The quoted contracts match their sources:**
  - **cli.ts.** It quotes eight modules, not nine: records.ts is not needed, because `appendEvent` validates.
    The signatures for loadNodes, buildGraph, readJournal, appendEvent, readReceipts, derive, isDone,
    frontier, statusFindings, activityState, pidAlive, writeNode, findingsBlock, renderSummary and
    renderDetail (`:446-471`) match each module's own contract word for word.
  - **`ViewInput`.** It is abbreviated (`graph; statuses;`) but compatible: `derive` returns a `Map`, which is
    assignable to `ReadonlyMap`.
  - **journal → records, view → activity, nodewrite-test → node.** Each matches (see the slices above).
- **Shared strings agree:**
  - finding lines: graph's `nodes [id, missingId]`, view's `findingLine` and CLI case 6;
  - the attempt line: view's `Attempt:` and CLI case 7;
  - the decision line: view's `Decision:`, the CLI's `decision = command name` and `by = deps.user`, and CLI
    case 10;
  - `Node.file = path.join(dir, name)`, set by node.ts and by nodewrite's `path.join(dir, id + ".yaml")`, and
    the CLI's `already exists (<its file>)`.
- **Three gaps cross slice boundaries:**
  - T1: s08-cli-test lacks the view formats.
  - A1: provisional spans s05, s11 and their tests.
  - A4: the types.ts comments versus the status contract.

## Order

- **Every slice can be written now.**
  - Each codes only against `src/types.ts`, which exists, and against signatures fixed in the same tasks file.
  - No slice waits on a wire format or runtime emission that is not built.
- **Before any test runs**, the coordinator must:
  - add `yaml` 2.9.1 to `package.json` and run `npm install` (it is not in `node_modules` yet);
  - add the `gdad` script.
- **The two cross-module tests:**
  - s10-nodewrite-test imports `./node.ts`, so it needs s01.
  - s08-cli-test spawns the real `src/cli.ts` under tsx, so it needs every module and the installed `yaml`.
- **Integration order:**
  1. records → journal.
  2. node → graph → frontier.
  3. status, activity and nodewrite.
  4. view.
  5. cli last. A red CLI test can come from any of the ten modules, so run it after the other nine pass.
- **Send order:** the pilot, s06-frontier, then the other 19.

## Split

- **Send together, after the must-fix items.**
  - The 20 pieces are independent enough: one file per slice, one owner per file, and a shared `types.ts`
    that already exists.
  - Implementation and test are written blind from the same contract text. I checked that pairing, and the
    only pair where the test lacks text it asserts is s08 (T1).
- **Merge or drop nothing.** s06-frontier and s09-activity each spend about 12k of thinking on about 60 lines,
  but merging either into status.ts would remove a boundary the CLI and view both use.
- **Two scope points for the owner (invariant 2: out-of-scope work stays a proposal until authorized):**
  - The tasks file says it covers "first-v0-push.md S01-S09" (`:1`). It renumbers them:
    - S07, human decisions, is folded into cli and status.
    - s10-nodewrite and s11-view are new.
  - The plan's S08 is a "Read-only CLI" (`first-v0-push.md:17`), but this CLI writes node files and journal
    events.
  - The owner's decision that nodes are machine-generated may already cover node writing. Confirm both before
    sending, since node writing and the five write commands are a third of the batch.
- **Before sending:**
  - **Flags:** pass `--model gemini-4-neon --thought-level medium --timeout 900`.
  - **Contract text:** fix C1, T1 and A4.
  - **Owner decisions:** settle A1, A2 and A3 with the owner.
  - **Then:** re-run the dry run.
  - **Review:** A1, A2 and C1 change behaviour, not wording, so the skill's rule calls for a re-review of
    s05, s08 and s11 and their tests (SKILL.md:65). T1 and A4 are wording only.
