You are a principal TypeScript engineer. You see only this prompt: no repository, no tools, no other slice's output. Do not use tools, do not read or write files, and do not run shell commands. Implement exactly the contract given, against the attached excerpts. Return only the file asked for, in the return format given.

=== REPOSITORY CONTEXT (1 excerpts) ===

### `src/types.ts` (repository GDAD, complete file)
````
// Shared reader types. Node fields follow schema/node.yaml, which Sab writes by hand.
// Status is never stored on a node; frontier.ts takes it as an input.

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
};

export type FindingKind =
  | 'unreadable' // the file could not be read, or its YAML did not parse
  | 'no_node' // the document has no top-level `node` mapping
  | 'missing_field' // a field from schema/node.yaml is absent; a default was used
  | 'wrong_type' // a field or list item has the wrong type; a default was used or the item dropped
  | 'unknown_field' // a field not in schema/node.yaml; ignored
  | 'duplicate_id' // two or more nodes claim one id: the one hard stop
  | 'missing_dependency' // depends_on names an id that no node has
  | 'self_dependency' // a node lists its own id in depends_on
  | 'cycle' // a dependency cycle between two or more nodes
  | 'done_before_dependency'; // a node is done while one of its dependencies is not

export type Finding = {
  kind: FindingKind;
  /** Node ids involved. Empty only when no node id is known (unreadable, no_node, missing id). */
  nodes: string[];
  /** Source file, when the finding comes from one file. */
  file?: string;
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
  /** Concurrency waves: wave 0 has no dependencies; wave k depends only on waves before k. Each wave ascending. */
  layers: string[][];
  /** Nodes that cannot be placed in a wave (cycle, self or missing dependency, or depends on such a node), ascending. */
  unordered: string[];
};

export type GraphResult =
  | { ok: true; graph: Graph; findings: Finding[] }
  | { ok: false; findings: Finding[] }; // duplicate ids: findings holds only duplicate_id findings

````

=== TASK SPECIFICATION ===

Slice id: s06-frontier-test
Target file: src/frontier.test.ts
Goal: executable specification for src/frontier.ts.

Environment:
- TypeScript ~5.9, strict, ES2023, module NodeNext, allowImportingTsExtensions: relative imports end in .ts
  (import type { Node } from './types.ts').
- Node.js 22+, run through tsx. Tests use node:test and node:assert/strict only (no vitest, no jest).
- Dependencies available: `yaml` 2.9.1 (import { parse } from 'yaml') and Node built-ins. Nothing else.
- src/types.ts (attached) is the shared contract. Import its types; never redefine or extend them.

Rules from the project's invariants that bind this code:
- Read-only. Nothing here writes to a node file or the node directory. Not a status flip, not a repaired
  edge, not a reformatted file. Humans own node definitions and dependencies.
- A problem in the graph is a Finding returned to the human, never a repair and never a refusal to read the
  rest. One bad node or edge does not stop the other nodes from being read, built and printed. The single
  hard stop is a duplicate node id.
- Every finding names the node ids involved. No finding is collapsed into a count or a flag.
- The frontier is eligibility, not an instruction to run anything. Nothing here dispatches or picks a node.
- Deterministic: same input, same output, same order. No clocks, randomness, network or environment reads.
- "Ascending" always means JavaScript's default string order (a < b, as Array.prototype.sort() with no
  comparator), never localeCompare.

You are writing the tests blind: the implementation is being written in parallel from the same contract,
and you will not see it. Test the contract, not a guess about the code.
- Import only the public surface named in the contract, plus types from './types.ts'.
- node:test (describe/it or test) and node:assert/strict. One named test per case below, plus any other
  case the contract states explicitly. Do not test behaviour the contract leaves open (detail wording
  beyond what it pins, error message text from the platform).
- Files: create fixtures under fs.mkdtempSync(path.join(os.tmpdir(), 'gdad-')) and remove them in an
  after/afterEach hook. No network, no user files, no interactive terminal.
- Build Node objects in full (every field of the type, including file) with a small local helper.

Build Graph values by hand for these tests (Map for nodes and dependents, arrays for layers and unordered);
do not import src/graph.ts. Only the fields frontier.ts reads matter, but every Graph field must be set.
Insert into graph.nodes in ascending id order, as the Graph type requires.

Contract under test:

Module src/frontier.ts. Public surface:

  export function frontier(graph: Graph, isDone: (id: string) => boolean): string[]
  export function statusFindings(graph: Graph, isDone: (id: string) => boolean): Finding[]

Status is supplied by the caller and is never read from a node. Status derivation is a later module; until
it exists nothing calls these functions outside tests, which supply synthetic completion.

frontier: the ids of nodes where isDone(id) is false and every id in the node's depends_on that names a node
in graph.nodes is one for which isDone is true; ascending. Dependencies are relationships between existing
nodes: an id that names no node is ignored, so a node whose dependencies are all missing is on the frontier
when not done. A node with no dependencies that is not done is on the frontier. A self dependency of a
not-done node keeps it off. graph.unordered is not consulted. The frontier is a list for a human, not a
dispatch decision.

statusFindings: for each node, ascending by id, for which isDone(id) is true, one 'done_before_dependency'
finding per dependency (in depends_on order, repeats counted once) that names an existing node for which
isDone is false; nodes [id, dependencyId], file = the node's file, detail like "a is done but its
dependency b is not". Missing dependencies are ignored here; buildGraph already reports them.

isDone is called only with ids of nodes in graph.nodes, and may be called any number of times.

Required cases:
1. Nothing done: the frontier is exactly the nodes with no dependencies, sorted.
2. Some done: a node whose dependencies are all done is eligible; one with any not-done dependency is not;
   done nodes are never on it.
3. Everything done: frontier [] and statusFindings [].
4. A dependency on an id with no node is ignored: b depends only on zz (no such node) and is on the frontier
   while not done; statusFindings ignores zz.
8. a depends on zz (no such node), b depends on a: with nothing done the frontier is [a]; with a done it is
   [b].
5. A done node with a not-done dependency gives one done_before_dependency finding, nodes [id, dep], file
   set; a repeated dependency gives one finding.
6. statusFindings is ordered by node id, then depends_on order.
7. isDone is only called with ids that are in graph.nodes (record the calls).

Return format: your whole reply has exactly this shape. The FILE line is the first line; the opening fence is
on the very next line; nothing comes before the FILE line or after the closing fence.

=== FILE: src/frontier.test.ts ===
```ts
<the complete file>
```

No omitted code, no pseudocode, no placeholders, no other files.
