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

Slice id: s08-cli
Target file: src/cli.ts
Goal: plain-text, read-only view of a node directory: nodes, concurrency waves, eligibility and every finding.

Ownership: return this one file. Do not modify other files, add dependencies, or redefine types from src/types.ts. Do not reimplement loading, graph building or frontier logic: call the modules named below.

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

Module src/cli.ts: the read-only command line view of a node directory. Public surface:

  export function main(argv: string[], out: (line: string) => void, err: (line: string) => void): number

argv is the arguments after the script name. Every printed line goes through `out` or `err`, one call per
line, without a trailing newline. main never calls process.exit and never writes to stdout or stderr
directly. At the bottom of the file, run it when the file is the entry point:

  // import { realpathSync } from 'node:fs'; import { pathToFileURL } from 'node:url';
  // realpathSync because Node resolves symlinks for import.meta.url but not for process.argv[1].
  if (process.argv[1] && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href) {
    process.exitCode = main(process.argv.slice(2), (l) => console.log(l), (l) => console.error(l));
  }

It uses loadNodes from './node.ts', buildGraph from './graph.ts', and frontier and statusFindings from
'./frontier.ts', with isDone = () => false. Their contracts:

  loadNodes(dir: string): { nodes: Node[]; findings: Finding[] }   // throws if dir cannot be read;
                                                                   // each node.file is path.join(dir, file name)
  buildGraph(nodes: Node[]): GraphResult                           // from './graph.ts'
  frontier(graph: Graph, isDone: (id: string) => boolean): string[]
  statusFindings(graph: Graph, isDone: (id: string) => boolean): Finding[]

Usage: gdad <node-dir> [node-id]

Exit codes: 0 the graph was read (findings do not change this); 1 duplicate node ids, graph not built;
2 usage error, unreadable directory, or unknown node id.

- No arguments or more than two: err "usage: gdad <node-dir> [node-id]", return 2.
- loadNodes throws: err "gdad: cannot read <node-dir>: <error message>", return 2.
- buildGraph returns ok: false: print the findings block (below) through out, holding the loadNodes
  findings then the duplicate_id findings (statusFindings is not called: there is no graph), then err
  "gdad: duplicate node ids; graph not built", return 1.

A finding line is: two spaces, "! ", kind, " [", nodes joined by ", ", "] ", detail, and when file is set,
" (" + file + ")". Example: "  ! missing_dependency [b, zz] b depends on zz, which has no node (nodes/b.yaml)".
The findings block is "Findings: <count>" followed by one finding line each. All findings, in this order:
loadNodes findings, then buildGraph findings, then statusFindings. None is dropped or merged.

Summary (one argument), through out, in this exact order:
  Nodes: <count>
  one line per node, ascending id: "  <id>  <title>" and, when depends_on is non-empty,
    "  [depends on: <unique dependencies in depends_on order, joined by ", ">]". An empty title prints
    as "(no title)". Example: "  b  Build b  [depends on: a]" (two spaces before the id, two between
    id and title, two before the bracket).
  Waves:
  one line per wave: "  <wave number starting at 1>: <ids joined by ", ">"; "  (none)" if there are none.
  "Unordered: <ids joined by ", ">", only when graph.unordered is non-empty.
  "Eligible now: <frontier ids joined by ", ">", or "Eligible now: (none)".
  the findings block (printed even when the count is 0, as "Findings: 0").

Node detail (two arguments; the second is a node id), through out:
- id not in graph.nodes: err "gdad: no node with id <id>", return 2.
  "<id>: <title or (no title)>"
  "Why: <why>", only when why is set.
  "Scope: <scope>"
  "Depends on: <unique dependencies in depends_on order, joined by ", ">" or "Depends on: (none)"
  "Depended on by: <graph.dependents of id joined by ", ">" or "Depended on by: (none)"
  "Acceptance criteria:" then "  <criterion id>  <criterion>" each, or "  (none)"
  "Milestones:" then "  - <milestone>" each, or "  (none)"
  the findings block restricted to findings whose nodes include the id.

Return format: your whole reply has exactly this shape. The FILE line is the first line; the opening fence is
on the very next line; nothing comes before the FILE line or after the closing fence.

=== FILE: src/cli.ts ===
```ts
<the complete file>
```

No omitted code, no pseudocode, no placeholders, no other files.
