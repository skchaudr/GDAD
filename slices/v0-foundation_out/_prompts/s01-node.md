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

Slice id: s01-node
Target file: src/node.ts
Goal: read node YAML files strictly into Node values and Findings.

Ownership: return this one file. Do not modify other files, add dependencies, or redefine types from src/types.ts.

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

Node file format (schema/node.yaml). One node per file, one YAML document, a top-level `node` mapping and
nothing else:

  node:
    id: string
    title: string
    why: string            # optional
    depends_on:
      - string
    scope: string
    acceptance_criteria:
      - id: string
        criterion: string
    milestones:
      - string

Every key except why is required. Empty strings and empty lists are present values.

Module src/node.ts. Public surface:

  export function parseNode(text: string, file: string): { node: Node | null; findings: Finding[] }
  export function loadNodes(dir: string): { nodes: Node[]; findings: Finding[] }

parseNode reads one file's text strictly and reports every problem as a Finding with `file` set to `file`:
- Parse with `parse` from 'yaml'. If it throws: node null, one finding kind 'unreadable', nodes [].
- If the parsed value is not a plain object with a `node` key whose value is a plain object (not null, not
  an array): node null, one finding kind 'no_node', nodes [].
- id must be a non-empty string. Otherwise node null, one finding kind 'missing_field' (absent or empty
  string) or 'wrong_type' (any other type, including null), field 'id', nodes []. Other problems in that
  file are still reported, also with nodes [].
- Once the id is known, every finding for that file has nodes [id].
- title and scope: string. Absent -> 'missing_field', value ''. Present but not a string (null included)
  -> 'wrong_type', value ''.
- why: optional string. Absent -> property not set, no finding. Present but not a string (null included)
  -> 'wrong_type', property not set.
- depends_on and milestones: arrays of strings. Absent -> 'missing_field', value []. Present but not an
  array (a single string included) -> 'wrong_type', value []. A non-string item (a number included) ->
  'wrong_type' with field like "depends_on[1]", item dropped. No conversion of any value. Items keep their
  order; repeated items are kept as written.
- acceptance_criteria: array of objects with a non-empty string id and a string criterion. Absent ->
  'missing_field', value []. Not an array -> 'wrong_type', value []. An item that is not a plain object, or
  whose id is not a non-empty string, or whose criterion is not a string -> 'wrong_type' with field like
  "acceptance_criteria[0]", item dropped. A numeric id such as 1 is a wrong type, not converted. An extra
  key on an otherwise valid item -> 'unknown_field' with field like "acceptance_criteria[0].note", item
  kept without the extra key.
- Any other key inside `node` -> 'unknown_field' with field set to the key, ignored. Any top-level key
  other than `node` -> 'unknown_field' with field set to that key, ignored.
- node.malformed is true when the file produced any finding, false otherwise. A malformed node is still
  returned whenever its id is known.
- The returned Node and each Criterion hold only their typed fields.
- Findings come in this order: id, title, why, depends_on, scope, acceptance_criteria, milestones, unknown
  keys inside `node` in file order, then unknown top-level keys in file order.
- `detail` is one plain sentence naming the field, e.g. "title is missing".
- node.file is the `file` argument unchanged.

loadNodes(dir) reads the files directly inside `dir` whose names end in ".yaml" or ".yml" (not
subdirectories, not other extensions), in ascending order of file name. Each file's path is
path.join(dir, name). It calls parseNode on each, collects the non-null nodes in that order, and
concatenates the findings in that order. A file that cannot be read gives one 'unreadable' finding for
that file. If `dir` itself cannot be read, the fs error is thrown unchanged. It never checks ids across
files: duplicates and dependencies belong to src/graph.ts.

Return format: your whole reply has exactly this shape. The FILE line is the first line; the opening fence is
on the very next line; nothing comes before the FILE line or after the closing fence.

=== FILE: src/node.ts ===
```ts
<the complete file>
```

No omitted code, no pseudocode, no placeholders, no other files.
