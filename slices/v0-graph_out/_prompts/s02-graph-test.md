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

Slice id: s02-graph-test
Target file: src/graph.test.ts
Goal: executable specification for src/graph.ts.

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

Contract under test:

Module src/graph.ts. Public surface:

  export function buildGraph(nodes: Node[]): GraphResult
  export function dependenciesOf(graph: Graph, id: string): string[]
  export function dependentsOf(graph: Graph, id: string): string[]

buildGraph:
- Duplicate ids: if any id appears on more than one node, return { ok: false, findings } with one
  'duplicate_id' finding per duplicated id, ascending by id, nodes [id], file = the first such node's file,
  detail naming every file that claims the id in input order. No other findings in that case.
- Otherwise ok: true. graph.nodes holds every node keyed by id, inserted in ascending id order.
- depends_on is a set: a repeated entry counts once and gives no finding.
- An entry naming no node -> 'missing_dependency', nodes [id, missingId], file = the node's file.
- A node listing its own id -> 'self_dependency', nodes [id], file = the node's file. That self edge is not
  also reported as a cycle.
- Cycles: one 'cycle' finding per strongly connected component of two or more nodes (over edges between
  existing nodes, self edges excluded), nodes = the component's ids ascending, no file, detail like
  "cycle among a, b, c".
- graph.dependents: every node id maps to the ids of nodes that list it in depends_on (existing nodes,
  excluding itself), ascending; [] when none.
- Dependencies are relationships between existing nodes. An id in depends_on that names no node is reported
  (above) and otherwise ignored: it does not affect placement, waves or the frontier.
- Placement. A node is unplaceable if it has a self dependency, belongs to a cycle, or depends (directly or
  transitively) on an unplaceable node. graph.unordered = the unplaceable ids,
  ascending. Every other node goes in graph.layers: a node with no dependencies is in wave 0; otherwise
  its wave is 1 + the highest wave among its dependencies. Each wave lists ids ascending. No empty waves.
  Every node id appears exactly once across layers and unordered.
- Findings order: missing_dependency and self_dependency per node in ascending id order (within one node,
  in depends_on order), then cycle findings ordered by each component's smallest id.
- Empty input -> ok: true, empty maps, layers [], unordered [], findings [].
- Never mutates the input nodes.

dependenciesOf(graph, id): every node id reachable from `id` by following depends_on edges to existing
nodes, transitively, excluding `id` itself, ascending. dependentsOf(graph, id): every node id that reaches
`id` that way, excluding `id`, ascending. Both terminate on cycles. An id not in the graph returns [].

Required cases:
1. Duplicate id across two nodes: ok false, exactly one duplicate_id finding, nodes [id], no other kinds.
2. Diamond a; b and c depend on a; d depends on b and c: layers [[a], [b, c], [d]], unordered [].
3. Missing dependency: b depends on a and zz -> missing_dependency nodes [b, zz]; b is placed as if zz were
   not listed (wave 1 after a), not unordered. A node whose only dependency is missing is in wave 0.
4. Self dependency: self_dependency nodes [x], no cycle finding, x unordered.
5. Two-node cycle and a separate three-node cycle: one cycle finding each with sorted members, ordered
   by smallest id; a node depending on a cycle member is unordered without its own finding.
6. A repeated depends_on entry counts once: no finding, one dependents entry.
7. graph.nodes iterates in ascending id order whatever the input order; dependents is complete and sorted.
8. dependenciesOf and dependentsOf are transitive, exclude the id, are sorted, terminate on a cycle, and
   return [] for an unknown id.
9. Every node appears exactly once across layers and unordered, for a mixed graph.
10. Empty input: ok true, layers [], unordered [], findings [].
11. Input nodes are not mutated (deep-equal to a copy taken before the call).

Return format: your whole reply has exactly this shape. The FILE line is the first line; the opening fence is
on the very next line; nothing comes before the FILE line or after the closing fence.

=== FILE: src/graph.test.ts ===
```ts
<the complete file>
```

No omitted code, no pseudocode, no placeholders, no other files.
