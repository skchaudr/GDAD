# v0 foundation batch (first-v0-push.md S01-S09): node reading, graph, records, status, frontier,
# activity, node writing, view and CLI. Data only, for ~/.claude/skills/parallel-slices/scripts/slices.py.
# Each module has an implementation slice and a test slice written blind from the same contract text;
# neither sees the other's return. One file per slice. Provisional: not accepted by Sab. Not sent.

REPOS = {"gdad": "/Users/sab-mini/repos/GDAD/.delta/worktrees/2pjvdvx5qs9r/GDAD"}

SYSTEM = (
    "You are a principal TypeScript engineer. You see only this prompt: no repository, no tools, no other "
    "slice's output. Do not use tools, do not read or write files, and do not run shell commands. Implement "
    "exactly the contract given, against the attached excerpts. Return only the file asked for, in the return "
    "format given."
)

_ENV = """\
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
"""

_NODE_YAML = """\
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
"""

_NODE_CONTRACT = _NODE_YAML + """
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
"""

_GRAPH_CONTRACT = """\
Module src/graph.ts. Public surface:

  export function buildGraph(nodes: Node[]): GraphResult
  export function dependenciesOf(graph: Graph, id: string): string[]
  export function dependentsOf(graph: Graph, id: string): string[]

buildGraph:
- Duplicate ids: if any id appears on more than one node, return { ok: false, findings } with one
  'duplicate_id' finding per duplicated id, ascending by id, nodes [id], file = the first such node's file,
  detail naming every file that claims the id in input order. No other findings in that case.
- Otherwise ok: true. graph.nodes holds every node keyed by id, inserted in ascending id order. A
  malformed node is a node like any other here.
- depends_on is a set: a repeated entry counts once and gives no finding.
- Dependencies are relationships between existing nodes. An entry naming no node -> 'missing_dependency',
  nodes [id, missingId], file = the node's file; it is otherwise ignored: it does not affect placement,
  layers or dependents.
- A node listing its own id -> 'self_dependency', nodes [id], file = the node's file. That self edge is not
  also reported as a cycle.
- Cycles: one 'cycle' finding per strongly connected component of two or more nodes (over edges between
  existing nodes, self edges excluded), nodes = the component's ids ascending, no file, detail like
  "cycle among a, b, c".
- graph.dependents: every node id maps to the ids of nodes that list it in depends_on (existing nodes,
  excluding itself), ascending; [] when none.
- Placement. A node is unplaceable if it has a self dependency, belongs to a cycle, or depends (directly or
  transitively) on an unplaceable node. graph.unordered = the unplaceable ids, ascending. Every other node
  goes in graph.layers (dependency depth, not a schedule): a node with no dependencies on existing nodes
  is in layer 0; otherwise its layer is 1 + the highest layer among its existing dependencies. Each layer
  lists ids ascending. No empty layers. Every node id appears exactly once across layers and unordered.
- Findings order: missing_dependency and self_dependency per node in ascending id order (within one node,
  in depends_on order), then cycle findings ordered by each component's smallest id.
- Empty input -> ok: true, empty maps, layers [], unordered [], findings [].
- Never mutates the input nodes.

dependenciesOf(graph, id): every node id reachable from `id` by following depends_on edges to existing
nodes, transitively, excluding `id` itself, ascending. dependentsOf(graph, id): every node id that reaches
`id` that way, excluding `id`, ascending. Both terminate on cycles. An id not in the graph returns [].
"""

_FRONTIER_CONTRACT = """\
Module src/frontier.ts. Public surface:

  export function frontier(graph: Graph, releases: (id: string) => boolean): string[]
  export function statusFindings(graph: Graph, releases: (id: string) => boolean): Finding[]

releases(id) is true when the node no longer holds its dependents back. The caller supplies it (the CLI
derives it from records); it is never read from a node. It is not "done": done means accepted by the
human.

frontier: the ids of nodes where node.malformed is false, releases(id) is false, and every id in the node's
depends_on that names a node in graph.nodes is one for which releases is true; ascending. An id that names
no node is ignored, so a node whose dependencies are all missing is on the frontier when it does not
release. A malformed node is never on the frontier, but it is an existing node: its dependents wait until
it releases. A self dependency of a node that does not release keeps it off. graph.unordered is not consulted. The frontier is a list
for a human, not a dispatch decision.

statusFindings: for each node, ascending by id, for which releases(id) is true, one 'ahead_of_dependency'
finding per dependency (in depends_on order, repeats counted once) that names an existing node for which
releases is false; nodes [id, dependencyId], file = the node's file, detail like "a releases its
dependents but its dependency b does not". Missing dependencies are ignored here; buildGraph already reports them.

releases is called only with ids of nodes in graph.nodes, and may be called any number of times.
"""

_RECORDS_CONTRACT = """\
Module src/records.ts: strict validation of the two record kinds (journal events and receipts). Pure.
Public surface:

  export function isTimestamp(value: unknown): value is string
  export function parseEvent(value: unknown): { ok: true; event: JournalEvent } | { ok: false; problems: string[] }
  export function parseReceipt(value: unknown, file: string): { ok: true; receipt: Receipt } | { ok: false; problems: string[] }
  export function serializeEvent(event: JournalEvent): string

isTimestamp: true only for a string matching /^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}(\\.\\d{1,3})?Z$/ for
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
"""

_JOURNAL_CONTRACT = """\
Module src/journal.ts: reading and appending the journal, and reading receipts. The only module that
writes the journal. Public surface:

  export function readJournal(file: string): { events: JournalEvent[]; findings: Finding[] }
  export function appendEvent(file: string, event: JournalEvent): void
  export function readReceipts(dir: string): { receipts: Receipt[]; findings: Finding[] }

It uses these functions from './records.ts' (do not reimplement them):

  parseEvent(value: unknown): { ok: true; event: JournalEvent } | { ok: false; problems: string[] }
  parseReceipt(value: unknown, file: string): { ok: true; receipt: Receipt } | { ok: false; problems: string[] }
  serializeEvent(event: JournalEvent): string   // one JSON line, no newline, keys in a fixed order

readJournal(file):
- If the file does not exist (ENOENT): { events: [], findings: [] }. Any other read error is thrown.
- The journal is UTF-8 JSON Lines. Split on "\\n"; a line that is empty or only whitespace is skipped
  without a finding. Line numbers are 1-based positions in that split.
- A line that JSON.parse rejects -> 'bad_record', nodes [], file, line, detail "line <n> is not JSON".
- A parsed line that parseEvent rejects -> 'bad_record', nodes [value.node] when value is an object whose
  node is a non-empty string, else []; file, line; detail = the problems joined by "; ".
- Accepted events are returned in file order. Bad lines are skipped, never fixed.

appendEvent(file, event):
- Validate with parseEvent first. If rejected, throw new Error("invalid journal event: " + problems joined
  by "; ") and write nothing.
- Create the parent directory if needed (recursive).
- If the file exists, is non-empty, and its last byte is not "\\n", append "\\n" first so a torn last line
  stays separate.
- Append serializeEvent(the parsed event) + "\\n" with fs.appendFileSync. Never truncate, rewrite or
  reorder the file.

readReceipts(dir):
- If dir does not exist (ENOENT): { receipts: [], findings: [] }. Any other error reading the directory
  is thrown.
- Reads the files directly inside dir whose names end in ".json", in ascending order of file name; each
  path is path.join(dir, name).
- A file that cannot be read, or whose text JSON.parse rejects -> 'unreadable', nodes [], file.
- A parsed value that parseReceipt rejects -> 'bad_record', nodes [value.node] when it is a non-empty
  string else [], file, detail = the problems joined by "; ".
- Accepted receipts are returned in file-name order.
"""

_STATUS_CONTRACT = """\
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
"""

_ACTIVITY_CONTRACT = """\
Module src/activity.ts: executor observation for running nodes. Public surface:

  export const STUCK_AFTER_MS = 90_000;
  export function activityState(status: NodeStatus, now: Date, isAlive: (pid: number) => boolean): ActivityState | null
  export function pidAlive(pid: number): boolean
  export function formatAge(ms: number): string

activityState (pure; time and liveness arrive as arguments):
- status.state !== 'running' -> null.
- status.lastActivity has a pid and isAlive(pid) is false -> 'dead'.
- now.getTime() - Date.parse(status.lastEventAt) > STUCK_AFTER_MS -> 'stuck'. (A running status always has
  lastEventAt; if it is missing, treat the age as 0.)
- status.lastActivity kind 'write' -> 'writing'.
- otherwise (kind 'read' or 'other', or no activity yet) -> 'thinking'.
isAlive is called at most once, only when lastActivity has a pid.

pidAlive(pid): process.kill(pid, 0); returns true if it does not throw, true if it throws with code
'EPERM' (the process exists but belongs to someone else), false for 'ESRCH', and rethrows anything else.

formatAge(ms): a negative ms counts as 0. Floor to whole units: under 60 seconds "<n>s"; under 60 minutes
"<n>m"; under 48 hours "<n>h"; otherwise "<n>d". Examples: 0 -> "0s", 59999 -> "59s", 60000 -> "1m",
3599999 -> "59m", 3600000 -> "1h", 172799999 -> "47h", 172800000 -> "2d".
"""

_NODEWRITE_CONTRACT = """\
Module src/nodewrite.ts: create new node files. The only module that writes node files, and it only ever
creates a file that does not exist. Public surface:

  export function validateNodeInput(input: NodeInput): string[]
  export function renderNode(input: NodeInput): string
  export function writeNode(dir: string, input: NodeInput): { ok: true; file: string } | { ok: false; problems: string[] }

validateNodeInput returns the problems that would make the file unwritable or unreadable, one plain
sentence each, [] when valid:
- id does not match /^[A-Za-z0-9][A-Za-z0-9._-]*$/ (it becomes a file name, and the reader requires a
  non-empty id).
- an acceptance criterion whose id is empty (the reader requires a non-empty criterion id), named by index.
It refuses nothing else. Empty titles, self or repeated dependencies, dependencies on missing ids and
repeated criterion ids are written as given: the reader and the graph report them as findings for the
human.

renderNode(input): the YAML text of the document { node: { id, title, why, depends_on, scope,
acceptance_criteria, milestones } } produced with `stringify` from 'yaml' with default options, keys in
exactly that order, why omitted when input.why is undefined, each criterion as { id, criterion } in that
order. The text ends with a newline. It does not validate. Round trip: the project's strict reader
(parseNode) reads renderNode(input) back as the same fields with no findings.

writeNode(dir, input):
- problems = validateNodeInput(input); if any, return { ok: false, problems } and write nothing.
- Create dir if needed (recursive). file = path.join(dir, input.id + ".yaml").
- Write renderNode(input) with fs.writeFileSync(file, text, { flag: 'wx' }). If that fails with EEXIST,
  return { ok: false, problems: [file + " already exists"] }. Other errors are thrown.
- Return { ok: true, file }.
It never checks ids in other files (the CLI does) and never modifies an existing file.
"""

_VIEW_CONTRACT = """\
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
"""

_CLI_CONTRACT = """\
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
"""

_RETURN = """\
Return format: your whole reply has exactly this shape. The FILE line is the first line; the opening fence is
on the very next line; nothing comes before the FILE line or after the closing fence.

=== FILE: {path} ===
```ts
<the complete file>
```

No omitted code, no pseudocode, no placeholders, no other files.
"""

_TEST_RULES = """\
You are writing the tests blind: the implementation is being written in parallel from the same contract,
and you will not see it. Test the contract, not a guess about the code.
- Import only the public surface named in the contract, plus types from './types.ts'.
- node:test (describe/it or test) and node:assert/strict. One named test per case below, plus any other
  case the contract states explicitly. Do not test behaviour the contract leaves open (detail and problem
  wording beyond what it pins, error message text from the platform).
- Files: create fixtures under fs.mkdtempSync(path.join(os.tmpdir(), 'gdad-')) and remove them in an
  after/afterEach hook. No network, no user files, no interactive terminal.
- Build values in full (every field of the type) with small local helpers.
"""


def _impl(cid, path, goal, contract, extra=""):
    return {
        "custom_id": cid,
        "output_files": [f"gdad:{path}"],
        "context_files": ["gdad:src/types.ts"],
        "prompt": f"Slice id: {cid}\nTarget file: {path}\nGoal: {goal}\n\nOwnership: return this one file. "
        "Do not modify other files, add dependencies, or redefine types from src/types.ts." + extra + "\n\n"
        + _ENV + "\n" + contract + "\n" + _RETURN.format(path=path),
    }


def _test(cid, path, subject, contract, cases, preface=""):
    return {
        "custom_id": cid,
        "output_files": [f"gdad:{path}"],
        "context_files": ["gdad:src/types.ts"],
        "prompt": f"Slice id: {cid}\nTarget file: {path}\nGoal: executable specification for {subject}.\n\n"
        + _ENV + "\n" + _TEST_RULES + preface + "\nContract under test:\n\n" + contract + "\nRequired cases:\n"
        + cases + "\n" + _RETURN.format(path=path),
    }


TASKS = [
    _impl("s01-node", "src/node.ts", "read node YAML files strictly into Node values and Findings.",
          _NODE_CONTRACT),
    _test("s01-node-test", "src/node.test.ts", "src/node.ts", _NODE_CONTRACT, """\
1. A complete valid node parses with every field, file unchanged, malformed false, no findings.
2. why absent: the property is not set, no finding, malformed false.
3. title absent: missing_field, field "title", nodes [id], title "", malformed true, node still returned.
4. id absent: node null, missing_field field "id", nodes []; a missing title in the same file is still
   reported with nodes [].
5. id is a number: node null, wrong_type field "id".
6. No top-level node key, and a node key holding a list: each gives node null and one no_node finding.
7. Invalid YAML (the literal text "node: [unclosed"): node null and one unreadable finding with file set.
8. Unknown key status inside node: unknown_field field "status"; node returned, malformed true, and the
   returned node has no status property. A second top-level key: unknown_field with that key.
9. depends_on given as a single string: wrong_type field "depends_on", value [], malformed true.
10. depends_on ["setup", 42]: wrong_type field "depends_on[1]", value ["setup"]; 42 is not converted.
11. A criterion with id 1 (a number): wrong_type field "acceptance_criteria[0]", item dropped. A criterion
    with an extra key: unknown_field field "acceptance_criteria[1].<key>", item kept without that key.
12. why: null and title: null (bare keys): both wrong_type.
13. Empty lists and an empty scope give no finding.
14. Findings order follows the contract for a file with several problems.
15. loadNodes reads .yaml and .yml files in name order, ignores a .md file and a subdirectory, sets file
    to path.join(dir, name), and keeps findings from a bad file while returning the good nodes.
16. loadNodes on an empty directory returns no nodes and no findings; on a missing directory it throws.
"""),
    _impl("s02-graph", "src/graph.ts", "build the dependency graph, report graph findings, and compute "
          "dependency depth layers.", _GRAPH_CONTRACT),
    _test("s02-graph-test", "src/graph.test.ts", "src/graph.ts", _GRAPH_CONTRACT, """\
1. Duplicate id across two nodes: ok false, exactly one duplicate_id finding, nodes [id], no other kinds.
2. Diamond a; b and c depend on a; d depends on b and c: layers [[a], [b, c], [d]], unordered [].
3. Missing dependency: b depends on a and zz -> missing_dependency nodes [b, zz]; b is in layer 1, not
   unordered. A node whose only dependency is missing is in layer 0.
4. Self dependency: self_dependency nodes [x], no cycle finding, x unordered.
5. Two-node cycle and a separate three-node cycle: one cycle finding each with sorted members, ordered by
   smallest id; a node depending on a cycle member is unordered without its own finding.
6. A repeated depends_on entry counts once: no finding, one dependents entry.
7. graph.nodes iterates in ascending id order whatever the input order; dependents is complete and sorted.
8. dependenciesOf and dependentsOf are transitive, exclude the id, are sorted, terminate on a cycle, and
   return [] for an unknown id.
9. Every node appears exactly once across layers and unordered, for a mixed graph.
10. Empty input: ok true, layers [], unordered [], findings [].
11. Input nodes are not mutated (deep-equal to a copy taken before the call).
12. A malformed node is placed like any other node.
"""),
    _impl("s06-frontier", "src/frontier.ts", "dependency eligibility from a caller-supplied releases predicate.",
          _FRONTIER_CONTRACT),
    _test("s06-frontier-test", "src/frontier.test.ts", "src/frontier.ts", _FRONTIER_CONTRACT, """\
1. Nothing releases: the frontier is exactly the non-malformed nodes with no dependencies, sorted.
2. Some release: a node whose dependencies all release is eligible; one with any dependency that does not
   release is not; releasing nodes are never on it.
3. Everything releases: frontier [] and statusFindings [].
4. b depends only on zz (no such node): b is on the frontier while it does not release; statusFindings
   ignores zz.
5. a depends on zz (no such node), b depends on a: nothing releases -> [a]; a releases -> [b].
6. A malformed root node m is never on the frontier; n depends on m: n is not eligible until m releases,
   then it is.
7. A releasing node with a dependency that does not release gives one ahead_of_dependency finding, nodes
   [id, dep], file set; a repeated dependency gives one finding.
8. statusFindings is ordered by node id, then depends_on order.
9. releases is only called with ids that are in graph.nodes (record the calls).
""", preface="""
Build Graph values by hand (Map for nodes and dependents, arrays for layers and unordered); do not import
src/graph.ts. Every Graph field and every Node field must be set. Insert into graph.nodes in ascending id
order, as the Graph type requires.
"""),
    _impl("s03-records", "src/records.ts", "strict validation and serialization of journal events and "
          "receipts.", _RECORDS_CONTRACT),
    _test("s03-records-test", "src/records.test.ts", "src/records.ts", _RECORDS_CONTRACT, """\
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
"""),
    _impl("s04-journal", "src/journal.ts", "read and append the journal, read receipts.", _JOURNAL_CONTRACT,
          " Do not reimplement validation or serialization: import them from './records.ts'."),
    _test("s04-journal-test", "src/journal.test.ts", "src/journal.ts", _JOURNAL_CONTRACT, """\
1. readJournal on a missing file: no events, no findings.
2. appendEvent creates the parent directory and the file; readJournal returns the event deep-equal.
3. Three appends: readJournal returns them in append order; the file has exactly three lines, each
   ending in "\\n".
4. appendEvent with an invalid event (attempt_result reached, no commit) throws an Error whose message
   starts "invalid journal event: ", and the file is unchanged (or still absent).
5. A file whose last line has no trailing newline (write it with fs.writeFileSync): appendEvent keeps the
   old line and the new event on separate lines; both readable.
6. A journal with a non-JSON line, a JSON line failing validation (with node "b"), a blank line and two
   valid lines: two events; findings are bad_record with line numbers 1-based (blank line counted, not
   reported), the validation one with nodes ["b"], the non-JSON one with nodes [].
7. readReceipts on a missing directory: empty. On a directory with a valid receipt, an invalid one (node
   "c"), a non-JSON file and a .txt file: one receipt with file = path.join(dir, name); a bad_record
   finding with nodes ["c"]; an unreadable finding; the .txt file ignored.
8. Receipts come back in ascending file-name order.
""", preface="""
Write receipt and journal fixtures as literal JSON text. Valid event example:
{"v":1,"type":"attempt_started","at":"2026-12-02T08:00:00Z","node":"a","attempt":"a-1","executor":"jules"}
Valid receipt example:
{"v":1,"node":"a","attempt":"a-1","commit":"abc123","verdict":"pass","evaluator":"jev","at":"2026-12-02T09:00:00Z","findings":[]}
"""),
    _impl("s05-status", "src/status.ts", "derive node status from journal events and receipts.",
          _STATUS_CONTRACT),
    _test("s05-status-test", "src/status.test.ts", "src/status.ts", _STATUS_CONTRACT, """\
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
"""),
    _impl("s09-activity", "src/activity.ts", "activity state and age for running nodes.", _ACTIVITY_CONTRACT),
    _test("s09-activity-test", "src/activity.test.ts", "src/activity.ts", _ACTIVITY_CONTRACT, """\
1. A status that is not running (each of not_started, evaluated_pass, blocked): null; isAlive not called.
2. Running, last activity write 10 s before now: writing. Read: thinking. Other: thinking. No activity,
   started 10 s before now: thinking.
3. Running, last event 91 s before now: stuck. Exactly 90 s: not stuck.
4. Running with a pid and isAlive returning false: dead, even when the last event is recent; with
   isAlive true it falls through to the other rules. isAlive is called once, with the pid.
5. No pid: isAlive not called.
6. formatAge for every example in the contract, and a negative input -> "0s".
7. pidAlive(process.pid) is true. pidAlive of a pid that does not exist (spawn a short child with
   child_process.spawnSync(process.execPath, ['-e', '']) and use its pid after it exits) is false.
"""),
    _impl("s10-nodewrite", "src/nodewrite.ts", "validate, render and create new node files.",
          _NODEWRITE_CONTRACT),
    _test("s10-nodewrite-test", "src/nodewrite.test.ts", "src/nodewrite.ts", _NODEWRITE_CONTRACT, """\
1. A valid input: validateNodeInput returns []; writeNode returns ok and file path.join(dir, id + ".yaml");
   the file exists.
2. Round trip with the strict reader: import { parseNode } from './node.ts' (contract: parseNode(text,
   file) returns { node: Node | null; findings: Finding[] }, and node.malformed is true when there is any
   finding). parseNode(renderNode(input), f) gives findings [] and a node deep-equal to
   { ...input, file: f, malformed: false }, for an input with why and one without.
3. Round trip keeps string criterion ids "1" and "2" as strings and keeps a depends_on id on a missing
   node.
4. renderNode omits why when undefined (no "why" in the text) and ends with "\\n".
5. Invalid inputs, each gives at least one problem and writeNode writes nothing: id "../x", id ".hidden",
   id "", id "a b", a criterion with id "".
8. Written as given, no problems: an empty title, depends_on containing the node's own id, a repeated
   depends_on id, two criteria with the same id.
6. writeNode when the file already exists: ok false with one problem ending "already exists"; the
   existing file content is unchanged.
7. writeNode creates a missing directory.
"""),
    _impl("s11-view", "src/view.ts", "render the summary and node detail as plain-text lines.",
          _VIEW_CONTRACT),
    _test("s11-view-test", "src/view.test.ts", "src/view.ts", _VIEW_CONTRACT, """\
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
""", preface="""
Build Graph, NodeStatus and Finding values by hand; do not import other project modules except view.ts.
Use now = new Date("2026-12-02T10:00:00Z") and timestamps relative to it.
"""),
    _impl("s08-cli", "src/cli.ts", "the gdad command: status, show, new, and the record commands.",
          _CLI_CONTRACT),
    _test("s08-cli-test", "src/cli.test.ts", "src/cli.ts, through main() with captured out and err",
          _CLI_CONTRACT, """\
1. Empty project (nodes dir with no files): status prints "Nodes: 0" ... "Findings: 0", exit 0.
2. Missing nodes directory: status exit 2, err starts "gdad: cannot read ".
3. new creates nodes/a.yaml (out "created " + path), then new b --depends-on a, then status: "Nodes: 2",
   lines "  a  not_started  ..." and "  b  not_started  ...  [depends on: a]", "Eligible now: a",
   "Findings: 0", exit 0. new works when the nodes directory does not exist yet.
4. new with an existing id: exit 2, err "gdad: node a already exists (" + path + ")".
5. new without --title: exit 2 and the usage line on err.
6. new c --depends-on zz: exit 0 and a findings block containing a line starting
   "  ! missing_dependency [c, zz] ".
Cases 7-11 are one story in one project holding only nodes a and b (b depends on a); every other case
builds its own project.
7. start a --executor jules: out "started a-1 on a"; journal file has one line; status shows a running
   and an "Active:" section; show a has "Attempt: a-1 (1 total), executor jules".
8. result a --outcome reached --commit abc: out "recorded attempt_result for a-1 on a"; status shows
   awaiting_evaluation.
9. Write a passing receipt for a-1 on commit abc into .gdad/receipts/r1.json: status shows a
   evaluated_pass and "Eligible now: b" (b depends on a).
10. reject a: a rejected, b no longer eligible; accept a (deps.user "sab"): show a has
    "Decision: accept by sab at <now ISO>".
11. start a again: "started a-2 on a"; status follows a-2 (running).
12. result on a node with no attempt: exit 2, err "gdad: b has no attempt". defer b with no attempt: exit
    0, out "recorded decision on b", and show b has "Status: deferred". result a --attempt zz
    --outcome blocked after start a: exit 0, out has a line starting "  ! orphan_record [a] ". start a
    --attempt a-1 a second time: exit 0, out has a line starting "  ! bad_record [a] ". start zz (no node
    file): exit 0, and the next status has a line starting "  ! unknown_node [zz] ".
13. result --outcome reached without --commit: exit 2, err starts "gdad: invalid journal event: ".
14. show zz: exit 2, err "gdad: no node with id zz". Unknown command: exit 2, usage line.
15. Two node files with one id y, plus a valid node a: status exit 1, duplicate_id finding line on out,
    err "gdad: duplicate node ids; graph not built". In the same project, start a --executor jules exits 0
    and appends.
16. -C <root> from a different deps.cwd reads that root.
17. A bad journal line shows as a bad_record finding in status; exit still 0.
18. Project with only node a (no dependencies): status has "Eligible now: a"; defer a; status has
    "Eligible now: (none)".
Cases 18 and 19 use a project with nodes and no journal, so no output depends on the clock.
18. The real entry point: spawnSync(process.execPath, ['--import', 'tsx', <absolute path of src/cli.ts>,
    '-C', root, 'status'], { cwd: <the repository root, the parent of the directory holding cli.ts>,
    encoding: 'utf8' }) prints the same summary lines on stdout and exits 0. Find src/cli.ts with
    fileURLToPath(new URL('./cli.ts', import.meta.url)).
19. The same through a symlink: fs.symlinkSync(<absolute path of src/cli.ts>, path.join(tmp, 'gdad.ts')),
    spawn that link the same way: same stdout, exit 0.
""", preface="""
These are end-to-end tests: build a temp project root and call main(argv, out, err, deps) with out and err
pushing into arrays and deps = { cwd: root, now: () => new Date("2026-12-02T10:00:00Z"), user: "tester",
isAlive: () => true } unless a case says otherwise. Create nodes with the `new` command, not hand-written
YAML, except where a case needs a broken or duplicate file (then write every key; only why is optional).
Assert whole lines where the contract pins them; for finding lines assert the prefix up to and including
"] ". Receipt fixture: {"v":1,"node":"a","attempt":"a-1","commit":"abc","verdict":"pass","evaluator":"jev",
"at":"2026-12-02T10:00:00Z","findings":[]}
""" + "\n" + _NODE_YAML + "\nOutput format (cli.ts prints these lines from src/view.ts unchanged):\n\n"
          + _VIEW_CONTRACT),
]
