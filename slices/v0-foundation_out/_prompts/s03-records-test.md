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

Slice id: s03-records-test
Target file: src/records.test.ts
Goal: executable specification for src/records.ts.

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

Module src/records.ts: strict validation of the two record kinds (journal events and receipts). Pure.
Public surface:

  export function isTimestamp(value: unknown): value is string
  export function parseEvent(value: unknown): { ok: true; event: JournalEvent } | { ok: false; problems: string[] }
  export function parseReceipt(value: unknown, file: string): { ok: true; receipt: Receipt } | { ok: false; problems: string[] }
  export function serializeEvent(event: JournalEvent): string

isTimestamp: true only for a string matching /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,3})?Z$/ for
which Date.parse is not NaN.

parseEvent(value): value must be a plain object. Keys and rules (types from src/types.ts):
- Every event: v is exactly the number 1; type is one of 'attempt_started', 'attempt_result', 'activity',
  'decision'; at passes isTimestamp; node is a non-empty string; attempt is a non-empty string, required
  for every type except decision, where it is optional (a decision without attempt is on the node).
- attempt_started: executor non-empty string; base_commit optional non-empty string.
- attempt_result: outcome 'reached' or 'blocked'; commit optional non-empty string, required when outcome is
  'reached'; detail optional string.
- activity: kind 'read', 'write' or 'other'; pid optional positive integer (Number.isInteger and > 0);
  detail optional string.
- decision: decision 'accept', 'reject', 'defer' or 'abandon'; by non-empty string; note optional string.
- Any key not listed for the event's type is a problem. An optional key present with the wrong type is a
  problem (optional means absent, not null).
- ok false carries every problem found, one plain sentence each naming the key, in this order: v, type,
  at, node, attempt, the type's own keys in the order listed above, then unknown keys in object order. If
  type is missing or invalid, type-specific keys are not checked and unknown-key checking is skipped.
- ok true returns a new object with only the listed keys, optional keys only when present.

parseReceipt(value, file): value must be a plain object with exactly these keys: v (the number 1), node
(non-empty string), attempt (non-empty string), commit (non-empty string), verdict ('pass', 'fail' or
'unevaluated'), evaluator (non-empty string), at (isTimestamp), findings (array). Each findings item is a
plain object with detail (string) and optional criterion (non-empty string) and no other keys. Any other
key, including `file`, is a problem. Problems are listed in the key order above (items as
"findings[2].detail"), then unknown keys in object order. ok true returns a new Receipt with only those
keys plus file = the `file` argument; findings items carry criterion only when present.

serializeEvent(event): JSON.stringify of an object holding the event's keys in this order: v, type, at,
node, attempt (only when present), then the type's own keys in the order listed above, optional keys only when present. No
trailing newline. It does not validate.

Required cases:
1. isTimestamp: "2026-12-02T08:15:00Z" and "2026-12-02T08:15:00.123Z" true; "2026-12-02 08:15:00",
   "2026-12-02T08:15:00+01:00", "2026-13-40T99:99:99Z", 1733127300000 and null false.
2. One valid event of each type parses ok, with optional keys present and absent; the returned object
   has exactly the listed keys.
3. v of 2, v of "1", and a missing type each give ok false.
4. attempt_result reached without commit: ok false with a problem naming commit; blocked without commit:
   ok true.
5. activity pid 0, -1, 1.5 and "123": each ok false. Optional detail: null is a problem.
6. An unknown key on an otherwise valid event: ok false, one problem naming the key.
7. Several problems on one event are all reported (problems.length equals the number of bad keys).
8. A valid receipt parses with file set from the argument; findings items with and without criterion.
9. A receipt carrying a `file` key, a verdict "passed", and a findings item with an extra key: each ok
   false.
10. serializeEvent puts keys in the contract order (compare the exact JSON string for one event of each
    type built with keys in a scrambled order) and omits absent optional keys.
12. A decision without attempt parses ok and serializes without an attempt key; an attempt_started,
    attempt_result or activity without attempt is ok false with a problem naming attempt.
11. parseEvent(JSON.parse(serializeEvent(e))) returns ok with an event deep-equal to e, for each type.

Return format: your whole reply has exactly this shape. The FILE line is the first line; the opening fence is
on the very next line; nothing comes before the FILE line or after the closing fence.

=== FILE: src/records.test.ts ===
```ts
<the complete file>
```

No omitted code, no pseudocode, no placeholders, no other files.
