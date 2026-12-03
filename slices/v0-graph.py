# Batch 1 of the v0 foundation: the graph reader (first-v0-push.md slices S01, S02, S06, S08-graph).
# Data only, for ~/.claude/skills/parallel-slices/scripts/slices.py. Each module has an implementation
# slice and a test slice written blind from the same contract text; neither sees the other's return.
# DRAFT: not reviewed, not sent.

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
"""

_NODE_YAML = """\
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
"""

_NODE_CONTRACT = _NODE_YAML + """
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
"""

_FRONTIER_CONTRACT = """\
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
"""

_CLI_CONTRACT = """\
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

It uses loadNodes from './node.ts' and buildGraph from './graph.ts'. It prints no frontier and no status:
status is derived from records by a later module, never assumed. Their contracts:

  loadNodes(dir: string): { nodes: Node[]; findings: Finding[] }   // throws if dir cannot be read;
                                                                   // each node.file is path.join(dir, file name)
  buildGraph(nodes: Node[]): GraphResult                           // from './graph.ts'

Usage: gdad <node-dir> [node-id]

Exit codes: 0 the graph was read (findings do not change this); 1 duplicate node ids, graph not built;
2 usage error, unreadable directory, or unknown node id.

- No arguments or more than two: err "usage: gdad <node-dir> [node-id]", return 2.
- loadNodes throws: err "gdad: cannot read <node-dir>: <error message>", return 2.
- buildGraph returns ok: false: print the findings block (below) through out, holding the loadNodes
  findings then the duplicate_id findings, then err
  "gdad: duplicate node ids; graph not built", return 1.

A finding line is: two spaces, "! ", kind, " [", nodes joined by ", ", "] ", detail, and when file is set,
" (" + file + ")". Example: "  ! missing_dependency [b, zz] b depends on zz, which has no node (nodes/b.yaml)".
The findings block is "Findings: <count>" followed by one finding line each. All findings, in this order:
loadNodes findings, then buildGraph findings. None is dropped or merged.

Summary (one argument), through out, in this exact order:
  Nodes: <count>
  one line per node, ascending id: "  <id>  <title>" and, when depends_on is non-empty,
    "  [depends on: <unique dependencies in depends_on order, joined by ", ">]". An empty title prints
    as "(no title)". Example: "  b  Build b  [depends on: a]" (two spaces before the id, two between
    id and title, two before the bracket).
  Waves:
  one line per wave: "  <wave number starting at 1>: <ids joined by ", ">"; "  (none)" if there are none.
  "Unordered: <ids joined by ", ">", only when graph.unordered is non-empty.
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
  case the contract states explicitly. Do not test behaviour the contract leaves open (detail wording
  beyond what it pins, error message text from the platform).
- Files: create fixtures under fs.mkdtempSync(path.join(os.tmpdir(), 'gdad-')) and remove them in an
  after/afterEach hook. No network, no user files, no interactive terminal.
- Build Node objects in full (every field of the type, including file) with a small local helper.
"""

TASKS = [
    {
        "custom_id": "s01-node",
        "output_files": ["gdad:src/node.ts"],
        "context_files": ["gdad:src/types.ts", "gdad:schema/node.yaml"],
        "prompt": "Slice id: s01-node\nTarget file: src/node.ts\nGoal: read node YAML files leniently into "
        "Node values and Findings.\n\nOwnership: return this one file. Do not modify other files, add "
        "dependencies, or redefine types from src/types.ts.\n\n" + _ENV + "\n" + _NODE_CONTRACT + "\n"
        + _RETURN.format(path="src/node.ts"),
    },
    {
        "custom_id": "s01-node-test",
        "output_files": ["gdad:src/node.test.ts"],
        "context_files": ["gdad:src/types.ts", "gdad:schema/node.yaml"],
        "prompt": "Slice id: s01-node-test\nTarget file: src/node.test.ts\nGoal: executable specification "
        "for src/node.ts.\n\n" + _ENV + "\n" + _TEST_RULES + "\nContract under test:\n\n" + _NODE_CONTRACT
        + """
Required cases:
1. A complete valid node parses with every field, file unchanged, and no findings.
2. why absent: the property is not set and there is no finding.
3. title absent: missing_field, field "title", nodes [id], title "".
4. depends_on absent: missing_field, value [].
5. id absent: node null, missing_field field "id", nodes []; a missing title in the same file is still
   reported with nodes [].
6. id is a number: node null, wrong_type field "id".
7. No top-level node key, and a node key holding a list: each gives node null and one no_node finding.
8. Invalid YAML (use the literal text "node: [unclosed"): node null and one unreadable finding with the
   file set.
9. Unknown key status inside node: unknown_field field "status"; the node is still returned.
10. A criterion item missing criterion: wrong_type field "acceptance_criteria[0]"; the item is dropped
    and the valid items stay in order.
11. depends_on given as a string: wrong_type, value []. A number inside milestones: wrong_type field
    "milestones[1]", item dropped.
12. Empty lists and empty strings for scope give no finding.
13. Findings order follows the contract for a file with several problems.
14. loadNodes reads .yaml and .yml files in name order, ignores a .md file and a subdirectory, sets
    file to path.join(dir, name), and keeps findings from a bad file while returning the good nodes.
15. loadNodes on an empty directory returns no nodes and no findings; on a missing directory it throws.
""" + "\n" + _RETURN.format(path="src/node.test.ts"),
    },
    {
        "custom_id": "s02-graph",
        "output_files": ["gdad:src/graph.ts"],
        "context_files": ["gdad:src/types.ts"],
        "prompt": "Slice id: s02-graph\nTarget file: src/graph.ts\nGoal: build the dependency graph, report "
        "graph findings, and group nodes into concurrency waves.\n\nOwnership: return this one file. Do not "
        "modify other files, add dependencies, or redefine types from src/types.ts.\n\n" + _ENV + "\n"
        + _GRAPH_CONTRACT + "\n" + _RETURN.format(path="src/graph.ts"),
    },
    {
        "custom_id": "s02-graph-test",
        "output_files": ["gdad:src/graph.test.ts"],
        "context_files": ["gdad:src/types.ts"],
        "prompt": "Slice id: s02-graph-test\nTarget file: src/graph.test.ts\nGoal: executable specification "
        "for src/graph.ts.\n\n" + _ENV + "\n" + _TEST_RULES + "\nContract under test:\n\n" + _GRAPH_CONTRACT
        + """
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
""" + "\n" + _RETURN.format(path="src/graph.test.ts"),
    },
    {
        "custom_id": "s06-frontier",
        "output_files": ["gdad:src/frontier.ts"],
        "context_files": ["gdad:src/types.ts"],
        "prompt": "Slice id: s06-frontier\nTarget file: src/frontier.ts\nGoal: dependency eligibility from a "
        "caller-supplied done predicate.\n\nOwnership: return this one file. Do not modify other files, add "
        "dependencies, or redefine types from src/types.ts.\n\n" + _ENV + "\n" + _FRONTIER_CONTRACT + "\n"
        + _RETURN.format(path="src/frontier.ts"),
    },
    {
        "custom_id": "s06-frontier-test",
        "output_files": ["gdad:src/frontier.test.ts"],
        "context_files": ["gdad:src/types.ts"],
        "prompt": "Slice id: s06-frontier-test\nTarget file: src/frontier.test.ts\nGoal: executable "
        "specification for src/frontier.ts.\n\n" + _ENV + "\n" + _TEST_RULES + """
Build Graph values by hand for these tests (Map for nodes and dependents, arrays for layers and unordered);
do not import src/graph.ts. Only the fields frontier.ts reads matter, but every Graph field must be set.
Insert into graph.nodes in ascending id order, as the Graph type requires.
""" + "\nContract under test:\n\n" + _FRONTIER_CONTRACT + """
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
""" + "\n" + _RETURN.format(path="src/frontier.test.ts"),
    },
    {
        "custom_id": "s08-cli",
        "output_files": ["gdad:src/cli.ts"],
        "context_files": ["gdad:src/types.ts"],
        "prompt": "Slice id: s08-cli\nTarget file: src/cli.ts\nGoal: plain-text, read-only view of a node "
        "directory: nodes, dependency depth and every finding.\n\nOwnership: return this one "
        "file. Do not modify other files, add dependencies, or redefine types from src/types.ts. Do not "
        "reimplement loading or graph building: call the modules named below.\n\n" + _ENV
        + "\n" + _CLI_CONTRACT + "\n" + _RETURN.format(path="src/cli.ts"),
    },
    {
        "custom_id": "s08-cli-test",
        "output_files": ["gdad:src/cli.test.ts"],
        "context_files": ["gdad:src/types.ts"],
        "prompt": "Slice id: s08-cli-test\nTarget file: src/cli.test.ts\nGoal: executable specification for "
        "src/cli.ts, through main() with captured out and err.\n\n" + _ENV + "\n" + _TEST_RULES + """
These are end-to-end tests: write node YAML files into a temp directory and call main([dir]) or
main([dir, id]) with out and err that push into arrays. Assert whole lines where the contract pins them.
Detail text after "] " is not pinned except where the contract quotes it; for finding lines assert the
prefix up to and including "] ".
Every key in the node format except why is required: an absent key is a missing_field finding. Fixtures that
expect no findings must write every key, with [] or '' where empty.
""" + "\n" + _NODE_YAML + "\nContract under test:\n\n" + _CLI_CONTRACT + """
Required cases:
1. Summary of a valid diamond (a; b, c depend on a; d depends on b and c): exact lines for Nodes, each node
   line, Waves 1-3, "Findings: 0", exit 0, nothing on err, and no line starting "Eligible".
2. A node with a missing dependency: exit 0, no "Unordered:" line, the node still listed in a wave, and a
   finding line starting
   "  ! missing_dependency [b, zz] " that ends with " (" + path.join(dir, file) + ")".
3. A file with an unknown field and a file with no node key: both findings printed, exit 0, other nodes
   still listed.
4. Two files with one id: exit 1, the duplicate_id finding line on out, the pinned err line.
5. Node detail for b: exact lines for title, Scope, Depends on, Depended on by, criteria and milestones,
   with "Why:" present when why is set and absent when not.
6. Unknown node id: exit 2 and the pinned err line. No arguments: exit 2 and the usage line.
7. A directory that does not exist: exit 2, err starts with "gdad: cannot read ".
8. An empty title prints "(no title)".
9. The real entry point: spawnSync(process.execPath, ['--import', 'tsx', <absolute path of src/cli.ts>,
   dir], { cwd: <the repository root, the parent of the directory holding cli.ts>, encoding: 'utf8' })
   prints the same summary lines on stdout and exits 0. Find src/cli.ts from the test file with
   fileURLToPath(new URL('./cli.ts', import.meta.url)).
10. The same through a symlink: fs.symlinkSync(<absolute path of src/cli.ts>, path.join(tmp, 'gdad.ts')),
    spawn that link the same way: same stdout, exit 0. (A guard that compares against the unresolved
    argv[1] prints nothing here.)
""" + "\n" + _RETURN.format(path="src/cli.test.ts"),
    },
]
