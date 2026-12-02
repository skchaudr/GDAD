You are a principal TypeScript engineer. You see only this prompt: no repository, no tools, no other slice's output. Do not use tools, do not read or write files, and do not run shell commands. Implement exactly the contract given, against the attached excerpts. Return only the file asked for, in the return format given.

=== REPOSITORY CONTEXT (2 excerpts) ===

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

### `schema/node.yaml` (repository GDAD, complete file)
````
node:
  id: string
  title: string
  why: string
  depends_on:
    - string
  scope: string
  acceptance_criteria:
    - id: string
      criterion: string
  milestones:
    - string


# id
# TBT: Local or universal ID - review Claude or Delta thread 
#

# title
#
#

# why (OPTIONAL)
# Explicit human intent for a specific slice of the graph. Should not be seen as in competition with acceptance criteria or milestones, simply just context.
# The best argument for provisional nodes and proactive evaluation is when `why` and the current implementation do not match.

# depends_on
#
#

# scope
#
#

# acceptance_criteria
#
#

# acceptance_criteria.id
#
#

# acceptance_criteria.criterion
#
#

# milestones
#
#

````

=== TASK SPECIFICATION ===

Slice id: s01-node
Target file: src/node.ts
Goal: read node YAML files leniently into Node values and Findings.

Ownership: return this one file. Do not modify other files, add dependencies, or redefine types from src/types.ts.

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

Node file format (schema/node.yaml, hand-written by the project owner). One node per file, one YAML
document, a top-level `node` mapping:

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

Module src/node.ts. Public surface:

  export function parseNode(text: string, file: string): { node: Node | null; findings: Finding[] }
  export function loadNodes(dir: string): { nodes: Node[]; findings: Finding[] }

parseNode reads one file's text leniently and reports every problem as a Finding with `file` set to `file`:
- Parse with `parse` from 'yaml'. If it throws: node null, one finding kind 'unreadable', nodes [].
- If the parsed value is not an object with a `node` key whose value is a plain object (not null, not an
  array): node null, one finding kind 'no_node', nodes [].
- id must be a non-empty string. Otherwise node null, one finding kind 'missing_field' (absent or empty
  string) or 'wrong_type' (any other type), field 'id', nodes []. Other field problems are still reported
  for that file, also with nodes [].
- Once the id is known, every finding for that file has nodes [id].
- title and scope: string. Absent -> 'missing_field', value ''. Present but not a string -> 'wrong_type',
  value ''.
- why: optional string. Absent -> property not set and no finding. Present but not a string -> 'wrong_type'
  and the property is not set.
- depends_on and milestones: arrays of strings. Absent -> 'missing_field', value []. Present but not an
  array -> 'wrong_type', value []. A non-string item -> 'wrong_type' with field like "depends_on[1]", item
  dropped. Items keep their order; repeated items are kept as written.
- acceptance_criteria: array of { id: string, criterion: string }. Absent -> 'missing_field', value [].
  Not an array -> 'wrong_type', value []. An item that is not an object with string id and string
  criterion -> 'wrong_type' with field like "acceptance_criteria[0]", item dropped. Extra keys on an item
  are ignored without a finding.
- Any other key inside `node` -> 'unknown_field' with field set to the key, ignored. Keys outside `node`
  are ignored without a finding.
- An empty list or empty string is present, not missing: no finding (except id, above).
- The returned Node and each Criterion hold only their typed fields: no extra or unknown keys copied over.
- Findings come in this order: id, title, why, depends_on, scope, acceptance_criteria, milestones, then
  unknown fields in the order they appear in the file.
- `detail` is one plain sentence naming the field, e.g. "title is missing; using an empty title".
- node.file is the `file` argument unchanged.

loadNodes(dir) reads the files directly inside `dir` whose names end in ".yaml" or ".yml" (not
subdirectories, not other extensions), in ascending order of file name by plain string comparison. Each
file's path is path.join(dir, name). It calls parseNode on each, collects the non-null nodes in that order,
and concatenates the findings in that order. A file that cannot be read gives one 'unreadable' finding for
that file. If `dir` itself cannot be read, the fs error is thrown unchanged. It never checks ids across
files: duplicates and dependencies belong to src/graph.ts.

Return format: your whole reply has exactly this shape. The FILE line is the first line; the opening fence is
on the very next line; nothing comes before the FILE line or after the closing fence.

=== FILE: src/node.ts ===
```ts
<the complete file>
```

No omitted code, no pseudocode, no placeholders, no other files.
