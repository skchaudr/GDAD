You are a principal TypeScript engineer. You see only this prompt: no repository, no tools, no other slice's output. Do not use tools, do not read or write files, and do not run shell commands. Implement exactly the contract given, against the attached excerpts. Return only the file asked for, in the return format given.

=== REPOSITORY CONTEXT (1 excerpts) ===

### `src/types.ts` (repository GDAD, complete file)
````
// Shared types for the GDAD foundation. Provisional: not accepted by Sab.
// Node fields follow schema/node.yaml. Nodes are machine-generated and read strictly.
// Status is never stored on a node; it is derived from the journal and receipts.

export type Criterion = { id: string; criterion: string };

export type Node = {
  id: string;
  title: string;
  why?: string;
  depends_on: string[];
  scope: string;
  acceptance_criteria: Criterion[];
  milestones: string[];
  /** Path of the YAML file the node was read from, exactly as the loader built it. */
  file: string;
  /** True when the file had any schema finding. A malformed node is a real node that is never eligible. */
  malformed: boolean;
};

export type FindingKind =
  | 'unreadable' // a node or receipt file could not be read or did not parse (a bad journal line is bad_record)
  | 'no_node' // the document has no top-level `node` mapping
  | 'missing_field' // a required field is absent
  | 'wrong_type' // a field or list item has the wrong type
  | 'unknown_field' // a field not in the schema
  | 'duplicate_id' // two or more nodes claim one id: the one hard stop
  | 'missing_dependency' // depends_on names an id that no node has
  | 'self_dependency' // a node lists its own id in depends_on
  | 'cycle' // a dependency cycle between two or more nodes
  | 'ahead_of_dependency' // a node releases its dependents while one of its dependencies does not
  | 'bad_record' // a journal line or receipt failed validation; it was skipped
  | 'unknown_node' // a journal event or receipt names a node id that has no node
  | 'orphan_record'; // a result, activity, decision or receipt names an attempt that was never started

export type Finding = {
  kind: FindingKind;
  /** Node ids involved. Empty only when no node id is known. */
  nodes: string[];
  /** Source file, when the finding comes from one file. */
  file?: string;
  /** 1-based line, for a journal line. */
  line?: number;
  /** Field path for missing_field, wrong_type and unknown_field, e.g. "title" or "acceptance_criteria[2]". */
  field?: string;
  /** One line a human reads without help. */
  detail: string;
};

export type Graph = {
  /** Keyed by node id; iteration order is ids ascending. */
  nodes: ReadonlyMap<string, Node>;
  /** Every node id -> ids of nodes that list it in depends_on, ascending. Nodes with none map to []. */
  dependents: ReadonlyMap<string, string[]>;
  /** Dependency depth: layer 0 has no dependencies on existing nodes; layer k depends only on layers before k.
   *  Structure, not a schedule. Each layer ascending. */
  layers: string[][];
  /** Nodes that cannot be placed in a layer (cycle, self dependency, or depends on such a node), ascending. */
  unordered: string[];
};

export type GraphResult =
  | { ok: true; graph: Graph; findings: Finding[] }
  | { ok: false; findings: Finding[] }; // duplicate ids: findings holds only duplicate_id findings

// ---- Records (machine-written, strict, append-only). Version 1. ----

/** ISO 8601 UTC with optional milliseconds, e.g. "2026-12-02T08:15:00Z" or "2026-12-02T08:15:00.123Z". */
export type Timestamp = string;

type EventBase = { v: 1; at: Timestamp; node: string; attempt: string };

export type AttemptStarted = EventBase & { type: 'attempt_started'; executor: string; base_commit?: string };

/** outcome 'reached' carries the result commit; 'blocked' may not. */
export type AttemptResult = EventBase & {
  type: 'attempt_result';
  outcome: 'reached' | 'blocked';
  commit?: string;
  detail?: string;
};

export type ActivityKind = 'read' | 'write' | 'other';

/** An executor observation: what the executor last did. */
export type Activity = EventBase & { type: 'activity'; kind: ActivityKind; pid?: number; detail?: string };

export type DecisionKind = 'accept' | 'reject' | 'defer' | 'abandon';

/** A human decision on an attempt, or on the node when attempt is absent (e.g. deferring a node nothing has
 *  run on). A later decision replaces an earlier one; a new attempt_started ends the effect of earlier ones. */
export type Decision = Omit<EventBase, 'attempt'> & {
  type: 'decision';
  attempt?: string;
  decision: DecisionKind;
  by: string;
  note?: string;
};

export type JournalEvent = AttemptStarted | AttemptResult | Activity | Decision;

export type Verdict = 'pass' | 'fail' | 'unevaluated';

export type ReceiptFinding = { criterion?: string; detail: string };

/** One independent evaluation of one attempt's result commit. Written by the evaluator as one JSON file. */
export type Receipt = {
  v: 1;
  node: string;
  attempt: string;
  commit: string;
  verdict: Verdict;
  evaluator: string;
  at: Timestamp;
  findings: ReceiptFinding[];
  /** Path the receipt was read from; set by the reader, never present in the JSON. */
  file: string;
};

// ---- Derived status ----

export type State =
  | 'not_started' // no attempt_started and no decision for the node
  | 'running' // latest attempt has no result
  | 'blocked' // result outcome 'blocked'
  | 'awaiting_evaluation' // result reached, no receipt for the attempt
  | 'unmatched_receipt' // latest receipt evaluated a different commit than the result
  | 'evaluated_pass'
  | 'evaluated_fail'
  | 'unevaluated' // receipt verdict 'unevaluated': evaluation did not finish
  | 'accepted'
  | 'rejected'
  | 'deferred'
  | 'abandoned';

export type NodeStatus = {
  id: string;
  state: State;
  /** Number of registered attempts (a repeated attempt_started for the same attempt is not counted). */
  attempts: number;
  /** The latest attempt: the attempt of the node's last registered attempt_started. */
  attempt?: string;
  executor?: string;
  result?: AttemptResult;
  receipt?: Receipt;
  /** The decision in effect: on the latest attempt, or on the node after the latest attempt_started. */
  decision?: Decision;
  /** The latest activity event of the latest attempt. */
  lastActivity?: Activity;
  /** The `at` of the latest journal event of any type for the latest attempt. */
  lastEventAt?: Timestamp;
  /** Not accepted by the human: true for every node whose state is not 'accepted', including not_started. */
  provisional: boolean;
};

export type ActivityState = 'thinking' | 'writing' | 'stuck' | 'dead';

/** What the node writer takes: a Node without the reader-set fields. */
export type NodeInput = Omit<Node, 'file' | 'malformed'>;

````

=== TASK SPECIFICATION ===

Slice id: s11-view-test
Target file: src/view.test.ts
Goal: executable specification for src/view.ts.

Environment:
- TypeScript ~5.9, strict, ES2023, module NodeNext, allowImportingTsExtensions: relative imports end in .ts
  (import type { Node } from './types.ts').
- Node.js 22+, run through tsx. Tests use node:test and node:assert/strict only (no vitest, no jest).
- Dependencies available: `yaml` 2.9.1 (import { parse, stringify } from 'yaml') and Node built-ins.
  Nothing else.
- src/types.ts (attached) is the shared contract. Import its types; never redefine or extend them.

Rules from the project's invariants that bind this code:
- Humans own node definitions and dependencies. Only src/nodewrite.ts writes node files, and only new
  files: no module edits, repairs, reformats or deletes an existing node file.
- Records are append-only. Only src/journal.ts writes the journal, and only by appending one line; nothing
  rewrites, truncates or reorders it. Nothing in GDAD writes receipts: the evaluator writes them.
- Status is derived from records, never stored on a node and never assumed.
- Nodes and records are machine-written and read strictly: anything that does not match its schema is a
  Finding. Nothing converts a value toward what was probably meant (no number to string, no string to
  list).
- A problem is a Finding returned to the human, never a repair and never a refusal to read the rest. One
  bad node, edge or record does not stop the others from being read and shown. The single hard stop is a
  duplicate node id.
- Every finding names the node ids involved. No finding is collapsed into a count or a flag.
- The frontier is eligibility, not an instruction to run anything. Nothing here dispatches an executor.
- Pure modules (graph, frontier, records, status, activity except pidAlive, view) are deterministic: no
  clock, randomness, network, environment or filesystem reads; time arrives as an argument.
- "Ascending" always means JavaScript's default string order (a < b, as Array.prototype.sort() with no
  comparator), never localeCompare.

You are writing the tests blind: the implementation is being written in parallel from the same contract,
and you will not see it. Test the contract, not a guess about the code.
- Import only the public surface named in the contract, plus types from './types.ts'.
- node:test (describe/it or test) and node:assert/strict. One named test per case below, plus any other
  case the contract states explicitly. Do not test behaviour the contract leaves open (detail and problem
  wording beyond what it pins, error message text from the platform).
- Files: create fixtures under fs.mkdtempSync(path.join(os.tmpdir(), 'gdad-')) and remove them in an
  after/afterEach hook. No network, no user files, no interactive terminal.
- Build values in full (every field of the type) with small local helpers.

Build Graph, NodeStatus and Finding values by hand; do not import other project modules except view.ts.
Use now = new Date("2026-12-02T10:00:00Z") and timestamps relative to it.

Contract under test:

Module src/view.ts: plain-text rendering. Pure: returns lines, prints nothing. Public surface:

  export type ViewInput = {
    graph: Graph;
    statuses: ReadonlyMap<string, NodeStatus>;   // one entry per node id
    eligible: string[];                           // the frontier, ascending
    activity: ReadonlyMap<string, ActivityState>; // entries only for running nodes
    findings: Finding[];                          // every finding, already in display order
    now: Date;
  };
  export function findingLine(f: Finding): string
  export function findingsBlock(findings: Finding[]): string[]
  export function renderSummary(input: ViewInput): string[]
  export function renderDetail(id: string, input: ViewInput): string[]

It uses formatAge from './activity.ts': formatAge(ms: number): string, e.g. 45000 -> "45s", 180000 -> "3m".
Age of a status = formatAge(input.now.getTime() - Date.parse(status.lastEventAt)).

findingLine: two spaces, "! ", kind, " [", nodes joined by ", ", "] ", detail; then, when file is set,
" (" + file + ")" or, when line is also set, " (" + file + ":" + line + ")". Example:
"  ! missing_dependency [b, zz] b depends on zz, which has no node (nodes/b.yaml)".
findingsBlock: "Findings: <count>" then one findingLine each, in the given order.

A title prints as "(no title)" when empty. A list prints joined by ", ", or "(none)" when empty.
Dependencies print unique, in depends_on order.

renderSummary, in this exact order:
  "Nodes: <count>"
  one line per node, ascending id: "  <id>  <state>  <title>", then "  [depends on: <deps>]" when
  depends_on is non-empty, then "  (malformed)" when malformed. Example:
  "  b  running  Build b  [depends on: a]" (two spaces before the id and between parts).
  "Depth:" then one line per layer, "  <layer number starting at 1>: <ids>", or "  (none)" when there are
  no layers.
  "Unordered: <ids>", only when graph.unordered is non-empty.
  "Eligible now: <eligible ids or (none)>"
  "Active:" and one line per node in input.activity, ascending id:
  "  <id>  <attempt>  <executor>  <activity state>  last event <age> ago"; the whole section only when
  input.activity is non-empty.
  then findingsBlock(input.findings), printed even when empty ("Findings: 0").

renderDetail(id), for an id in graph.nodes:
  "<id>: <title>"
  "Why: <why>", only when why is set.
  "Scope: <scope>"
  "Depends on: <deps or (none)>"
  "Depended on by: <graph.dependents of id or (none)>"
  "Malformed: yes", only when malformed.
  "Status: <state>"
  "Provisional: yes" or "Provisional: no"
  "Eligible now: yes" or "Eligible now: no" (whether id is in eligible)
  only when status.attempt is set:
    "Attempt: <attempt> (<attempts> total), executor <executor>"
    when result is set: "Result: <outcome>", then " <commit>" when commit is set, then ": <detail>" when
      detail is set.
    when receipt is set: "Receipt: <verdict> by <evaluator> on <commit> at <at>", then one line per
      receipt finding: "  - [<criterion>] <detail>" when criterion is set, else "  - <detail>".
    when input.activity has id: "Activity: <activity state>, last event <age> ago".
    when lastActivity is set: "Last activity: <kind> at <at>", then ": <detail>" when detail is set.
  when decision is set (with or without an attempt): "Decision: <decision> by <by> at <at>", then
    "  Note: <note>" when note is set.
  "Acceptance criteria:" then "  <criterion id>  <criterion>" each, or "  (none)"
  "Milestones:" then "  - <milestone>" each, or "  (none)"
  findingsBlock of the findings whose nodes include id.

Required cases:
1. findingLine with file, with file and line, and without file: exact strings.
2. findingsBlock of [] is ["Findings: 0"].
3. Summary of a diamond (a accepted; b running with activity 'writing', last event 45 s before now; c
   not_started; d not_started), eligible [c], one finding: assert the exact full array of lines.
4. Summary with an unordered node, a malformed node, an empty title, and no running node: the
   "Unordered:" line, "  (malformed)" suffix, "(no title)", and no "Active:" section.
5. Summary with no nodes: "Nodes: 0", "Depth:", "  (none)", "Eligible now: (none)", "Findings: 0".
6. Detail of a node with why, attempt, result reached with commit and detail, receipt with two findings
   (one with criterion), decision with note, last activity with detail: assert the exact full array.
7. Detail of a not_started node: no Attempt, Result, Receipt, Decision or Activity lines;
   "Provisional: yes"; "Depended on by:" lists dependents.
9. Detail of a deferred node with no attempt (decision without attempt): no Attempt line; has
   "Status: deferred" and "Decision: defer by sab at <at>".
8. Detail findings are only those whose nodes include the id.

Return format: your whole reply has exactly this shape. The FILE line is the first line; the opening fence is
on the very next line; nothing comes before the FILE line or after the closing fence.

=== FILE: src/view.test.ts ===
```ts
<the complete file>
```

No omitted code, no pseudocode, no placeholders, no other files.
