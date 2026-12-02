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

Slice id: s05-status-test
Target file: src/status.test.ts
Goal: executable specification for src/status.ts.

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

Contract under test:

Module src/status.ts: derive each node's status from the journal and receipts. Pure. Public surface:

  export function derive(nodeIds: readonly string[], events: readonly JournalEvent[],
                         receipts: readonly Receipt[]): { statuses: Map<string, NodeStatus>; findings: Finding[] }
  export function releases(status: NodeStatus): boolean

derive:
- statuses holds one entry for every id in nodeIds, inserted in ascending id order.
- Events are processed in array order (journal order). `at` is never used to order events.
- An event whose node is not in nodeIds -> 'unknown_node', nodes [event.node], detail naming the event type
  and attempt; the event is otherwise ignored.
- attempt_started registers attempt (node, attempt). A second attempt_started for an already-registered
  (node, attempt) -> 'bad_record', nodes [node], detail "attempt <a> of <node> started twice"; ignored.
- Any other event that carries an attempt whose (node, attempt) was not registered by an earlier event in
  the array -> 'orphan_record', nodes [node]; ignored. A decision without attempt is never an orphan.
- attempts = the number of registered attempts of the node. The latest attempt is the attempt of the
  node's last registered attempt_started. executor comes from that attempt_started.
- For the latest attempt: result = its last attempt_result event; lastActivity = its last activity event;
  lastEventAt = the `at` of its last accepted event of any type that carries the latest attempt.
  Events of earlier attempts do not affect the status.
- decision = the node's last decision event, in array order, that either carries the latest attempt or has
  no attempt and comes after the latest attempt's attempt_started in the array. For a node with no
  registered attempt, any decision without attempt counts. (A human can defer, abandon, reject or accept a
  node before anything ran on it. A new attempt_started ends the effect of earlier decisions.)
- Receipts: a receipt whose node is not in nodeIds -> 'unknown_node', nodes [node]. A receipt whose
  (node, attempt) is never registered by any attempt_started in events -> 'orphan_record', nodes [node].
  Both are otherwise ignored. Among receipts for the latest attempt, the chosen receipt is the one with the
  greatest Date.parse(at); on a tie, the later one in the array.
- A node with no registered attempt: attempts 0; attempt, executor, result, receipt, lastActivity and
  lastEventAt not set; state from its decision (rule 1 below) when one counts, else 'not_started'.
- state otherwise, first match wins:
  1. decision set -> 'accepted', 'rejected', 'deferred' or 'abandoned' (from accept, reject, defer,
     abandon). A human decision applies whatever the evaluation state, including a running attempt.
  2. no result -> 'running'.
  3. result.outcome 'blocked' -> 'blocked'.
  4. no chosen receipt -> 'awaiting_evaluation'.
  5. receipt.commit !== result.commit -> 'unmatched_receipt'.
  6. verdict 'pass' -> 'evaluated_pass'; 'fail' -> 'evaluated_fail'; 'unevaluated' -> 'unevaluated'.
- result, receipt (the chosen one, even when unmatched), decision and lastActivity are set whenever they
  exist, whatever the state.
- provisional = state !== 'accepted' (the owner's definition: provisional means not accepted by the human).
- Findings in input order: event findings in array order, then receipt findings in array order.
- Never mutates its inputs.

releases(status): true when state is 'accepted' or 'evaluated_pass', false otherwise. Reason, from the
project's invariant 1: independently evaluated provisional progress may continue without human review
between nodes, so an evaluated pass releases dependents; a rejection, failure, block or unfinished
evaluation does not. An evaluated pass is still not done: done means accepted by the human. A later
rejection stops the node releasing.

Required cases:
1. No events: every node not_started, attempts 0, provisional true, optional fields absent; statuses
   iterate in ascending id order whatever nodeIds order.
2. attempt_started only: running, attempts 1, attempt and executor set, lastEventAt = its at,
   provisional true.
3. Result blocked: blocked. Result reached, no receipt: awaiting_evaluation.
4. Reached with a receipt on the same commit: pass -> evaluated_pass, fail -> evaluated_fail,
   unevaluated -> unevaluated; receipt set.
5. Receipt on a different commit: unmatched_receipt, receipt still set.
6. Two receipts for the attempt: the later `at` wins; equal `at`: the later in the array wins.
7. Decisions: accept -> accepted, provisional false; reject after a pass -> rejected with receipt still
   set; a later decision replaces an earlier one; abandon on a running attempt -> abandoned.
8. A second attempt: status follows the latest attempt only; attempts 2; the first attempt's receipt and
   decision do not apply.
15. Decisions without attempt: defer on a node with no attempt -> deferred, attempts 0, decision set,
    attempt unset, provisional true; accept on a node with no attempt -> accepted, provisional false; a
    decision without attempt after a reached result replaces the attempt's state; an attempt_started after
    a decision without attempt -> running, decision unset. Never orphan_record.
9. Activity events set lastActivity (the last one) and lastEventAt.
10. An event for an unknown node -> unknown_node; a result for an attempt never started -> orphan_record;
    a result before its attempt_started in the array -> orphan_record; a repeated attempt_started ->
    bad_record. None of them changes any status.
11. A receipt for an unknown node -> unknown_node; for an attempt never started -> orphan_record.
12. Findings: event findings in array order, then receipt findings.
13. releases: true for accepted and evaluated_pass; false for every other state.
14. Inputs are not mutated.

Return format: your whole reply has exactly this shape. The FILE line is the first line; the opening fence is
on the very next line; nothing comes before the FILE line or after the closing fence.

=== FILE: src/status.test.ts ===
```ts
<the complete file>
```

No omitted code, no pseudocode, no placeholders, no other files.
