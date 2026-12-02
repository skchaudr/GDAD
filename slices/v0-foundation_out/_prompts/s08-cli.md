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

Slice id: s08-cli
Target file: src/cli.ts
Goal: the gdad command: status, show, new, and the record commands.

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

Module src/cli.ts: the `gdad` command. It wires the modules together; it reimplements none of them.
Public surface:

  export type Deps = { cwd: string; now: () => Date; user: string; isAlive: (pid: number) => boolean };
  export function main(argv: string[], out: (line: string) => void, err: (line: string) => void,
                       deps?: Partial<Deps>): number

Defaults for deps: cwd process.cwd(), now () => new Date(), user os.userInfo().username, isAlive pidAlive.
argv is the arguments after the script name. Every printed line goes through `out` or `err`, one call per
line, no trailing newline. main never calls process.exit and never writes to stdout or stderr directly. At
the bottom of the file:

  // import { realpathSync } from 'node:fs'; import { pathToFileURL } from 'node:url';
  // realpathSync because Node resolves symlinks for import.meta.url but not for process.argv[1].
  if (process.argv[1] && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href) {
    process.exitCode = main(process.argv.slice(2), (l) => console.log(l), (l) => console.error(l));
  }

Modules it calls (their contracts):

  // './node.ts'
  loadNodes(dir: string): { nodes: Node[]; findings: Finding[] }  // throws if dir cannot be read
  // './graph.ts'
  buildGraph(nodes: Node[]): GraphResult
  // './journal.ts'
  readJournal(file: string): { events: JournalEvent[]; findings: Finding[] }  // missing file -> empty
  appendEvent(file: string, event: JournalEvent): void   // validates; throws Error("invalid journal event: ...")
  readReceipts(dir: string): { receipts: Receipt[]; findings: Finding[] }     // missing dir -> empty
  // './status.ts'
  derive(nodeIds: readonly string[], events: readonly JournalEvent[], receipts: readonly Receipt[]):
    { statuses: Map<string, NodeStatus>; findings: Finding[] }
  releases(status: NodeStatus): boolean
  // './frontier.ts'
  frontier(graph: Graph, releases: (id: string) => boolean): string[]
  statusFindings(graph: Graph, releases: (id: string) => boolean): Finding[]
  // './activity.ts'
  activityState(status: NodeStatus, now: Date, isAlive: (pid: number) => boolean): ActivityState | null
  pidAlive(pid: number): boolean
  // './nodewrite.ts'
  writeNode(dir: string, input: NodeInput): { ok: true; file: string } | { ok: false; problems: string[] }
  // './view.ts'
  type ViewInput = { graph; statuses; eligible: string[]; activity: ReadonlyMap<string, ActivityState>;
                     findings: Finding[]; now: Date }
  findingsBlock(findings: Finding[]): string[]
  renderSummary(input: ViewInput): string[]
  renderDetail(id: string, input: ViewInput): string[]

Project layout under the root: nodes in <root>/nodes, the journal at <root>/.gdad/journal.jsonl, receipts
in <root>/.gdad/receipts. The root is deps.cwd, or the directory given as `-C <dir>` when argv starts with
-C (resolved against deps.cwd).

Usage (the usage line, printed on err for any usage error, then return 2):
  "usage: gdad [-C <root>] [status | show <id> | new ... | start <id> ... | result <id> ... | activity <id> ... | accept|reject|defer|abandon <id> ...]"
Parse flags with parseArgs from 'node:util' (strict, allowPositionals). Unknown command, unknown flag,
missing positional or missing required flag -> usage error.

Exit codes: 0 success (findings do not change this); 1 duplicate node ids, graph not built (status and
show only); 2 usage error, unreadable file or directory, unknown node id for show, refused write.

A failure blocks only the commands that depend on it. Record commands (start, result, activity and the
decisions) never read node files: an executor's or a human's record is written whatever state the node
files are in, and problems with it appear as findings in the next `status`.

Any throw from loadNodes, readJournal or readReceipts: err "gdad: cannot read <path>: <error message>",
return 2. Any throw from writeNode: err "gdad: cannot write <nodes dir>: <error message>", return 2.

Loading for status and show: loadNodes(<root>/nodes), then buildGraph. If ok is false: out the
findingsBlock of the loadNodes findings then the duplicate_id findings, err "gdad: duplicate node ids;
graph not built", return 1. Then readJournal, readReceipts and derive over the graph's node ids.
released = (id) => releases(statuses.get(id)!).

The ViewInput: graph; statuses; eligible = frontier(graph, released) without the nodes whose state is 'deferred' or
'abandoned' (a human said not now, or not at all); activity = activityState for each
status whose state is 'running', non-null results only, with deps.now() and deps.isAlive; findings in this
order: loadNodes, buildGraph, readJournal, readReceipts, derive, statusFindings(graph, released); now =
deps.now().

Commands:
- no command, or `status`: out every line of renderSummary. Return 0.
- `show <id>`: id not in the graph -> err "gdad: no node with id <id>", return 2. Else out every line of
  renderDetail. Return 0.
- `new --id <id> --title <t> --scope <s> [--why <w>] [--depends-on <id>]... [--criterion <text>]...
  [--milestone <text>]...`: --id, --title and --scope required. Criteria get ids "1", "2", ... in the
  order given. loadNodes(<root>/nodes), treating a nodes directory that does not exist (ENOENT) as empty;
  duplicate ids elsewhere do not stop `new`. If a loaded node already has the id: err "gdad: node <id>
  already exists (<its file>)", return 2 (a second file with one id would stop the graph). writeNode(
  <root>/nodes, input); on ok false err "gdad: " + each problem, return 2. On ok: out "created <file>".
  Then load and build again: if ok is false, out the findingsBlock of its duplicate_id findings; otherwise,
  if any finding's nodes include the id, out the findingsBlock of those findings. Return 0.
Record commands read the journal and compute st = derive([id], events, []).statuses.get(id)! (id need
not have a node file).
- `start <id> --executor <name> [--attempt <a>] [--base <commit>]`: attempt defaults to "<id>-<n>" where
  n = st.attempts + 1. Append { v: 1, type: 'attempt_started', at: deps.now().toISOString(), node,
  attempt, executor, base_commit when given }. out "started <attempt> on <id>". Return 0. (A repeated
  attempt is appended; derive reports it.)
- `result <id> --outcome <reached|blocked> [--commit <c>] [--detail <d>] [--attempt <a>]`,
  `activity <id> --kind <read|write|other> [--pid <n>] [--detail <d>] [--attempt <a>]` and
  `accept|reject|defer|abandon <id> [--note <n>] [--attempt <a>]`: attempt defaults to st.attempt. If
  there is none and no --attempt was given: for result and activity, err "gdad: <id> has no attempt",
  return 2 (they report on an attempt); for a decision, the event has no attempt key (a decision on the
  node, e.g. deferring a node nothing has run on). An --attempt that was never started is appended as given; derive reports it as orphan_record.
  Build the event with at = deps.now().toISOString(); --pid becomes Number(value);
  decisions carry by = deps.user and decision = the command name. If appendEvent throws, err "gdad: " +
  the error message, return 2. out "recorded <type> for <attempt> on <id>" (type is the event type), or "recorded decision on <id>"
  for a decision without attempt.
  Return 0.
After any record command that appended, re-read the journal and run derive([id], events, []); if it gives
findings, out their findingsBlock (for example a repeated start or an attempt never started).

Return format: your whole reply has exactly this shape. The FILE line is the first line; the opening fence is
on the very next line; nothing comes before the FILE line or after the closing fence.

=== FILE: src/cli.ts ===
```ts
<the complete file>
```

No omitted code, no pseudocode, no placeholders, no other files.
