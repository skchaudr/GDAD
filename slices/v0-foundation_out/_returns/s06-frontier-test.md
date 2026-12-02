=== FILE: src/frontier.test.ts ===
```ts
import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { frontier, statusFindings } from './frontier.ts';
import type { Finding, Graph, Node } from './types.ts';

function compareAscending(left: string, right: string): number {
  if (left < right) return -1;
  if (left > right) return 1;
  return 0;
}

function makeNode(overrides: Partial<Node> & { id: string }): Node {
  return {
    id: overrides.id,
    title: overrides.title ?? `Node ${overrides.id}`,
    why: overrides.why ?? `Why ${overrides.id}`,
    depends_on: overrides.depends_on ?? [],
    scope: overrides.scope ?? `Scope for ${overrides.id}`,
    acceptance_criteria: overrides.acceptance_criteria ?? [
      { id: 'c1', criterion: `Criterion for ${overrides.id}` },
    ],
    milestones: overrides.milestones ?? ['m1'],
    file: overrides.file ?? `nodes/${overrides.id}.yaml`,
    malformed: overrides.malformed ?? false,
  };
}

function makeGraph(nodeList: Node[]): Graph {
  const sortedNodes = [...nodeList].sort((left, right) => compareAscending(left.id, right.id));
  const nodes = new Map<string, Node>();
  const dependents = new Map<string, string[]>();

  for (const node of sortedNodes) {
    nodes.set(node.id, node);
    dependents.set(node.id, []);
  }

  const remainingDeps = new Map<string, Set<string>>();
  for (const node of sortedNodes) {
    const existingDeps = new Set<string>();
    for (const dependencyId of node.depends_on) {
      if (nodes.has(dependencyId)) {
        existingDeps.add(dependencyId);
      }
    }
    remainingDeps.set(node.id, existingDeps);
    for (const dependencyId of existingDeps) {
      dependents.get(dependencyId)?.push(node.id);
    }
  }

  const layers: string[][] = [];
  let unplaced = sortedNodes.map((node) => node.id);

  while (unplaced.length > 0) {
    const ready = unplaced.filter((id) => (remainingDeps.get(id)?.size ?? 0) === 0);
    if (ready.length === 0) {
      break;
    }
    layers.push(ready);
    const readySet = new Set(ready);
    unplaced = unplaced.filter((id) => !readySet.has(id));
    for (const id of unplaced) {
      const deps = remainingDeps.get(id);
      if (deps) {
        for (const placedId of ready) {
          deps.delete(placedId);
        }
      }
    }
  }

  return {
    nodes,
    dependents,
    layers,
    unordered: unplaced,
  };
}

function releasesFromSet(released: ReadonlySet<string>): (id: string) => boolean {
  return (id: string) => released.has(id);
}

function assertAheadFindings(
  findings: Finding[],
  expected: ReadonlyArray<{ nodes: [string, string]; file: string }>,
): void {
  assert.deepEqual(
    findings.map((finding) => ({
      kind: finding.kind,
      nodes: finding.nodes,
      file: finding.file,
    })),
    expected.map((entry) => ({
      kind: 'ahead_of_dependency',
      nodes: entry.nodes,
      file: entry.file,
    })),
  );
  for (const finding of findings) {
    assert.equal(typeof finding.detail, 'string');
    assert.ok(finding.detail.length > 0);
  }
}

describe('frontier and statusFindings', () => {
  it('1. nothing releases: frontier is the non-malformed nodes with no dependencies, sorted', () => {
    const graph = makeGraph([
      makeNode({ id: 'c' }),
      makeNode({ id: 'a' }),
      makeNode({ id: 'b', malformed: true }),
      makeNode({ id: 'd', depends_on: ['a'] }),
    ]);
    const releases = () => false;

    assert.deepEqual(frontier(graph, releases), ['a', 'c']);
    assert.deepEqual(statusFindings(graph, releases), []);
  });

  it('2. some release: eligible when all dependencies release, ineligible otherwise, releasing nodes excluded', () => {
    const graph = makeGraph([
      makeNode({ id: 'a' }),
      makeNode({ id: 'b' }),
      makeNode({ id: 'c', depends_on: ['a'] }),
      makeNode({ id: 'd', depends_on: ['a', 'b'] }),
      makeNode({ id: 'e', depends_on: ['c'] }),
    ]);

    assert.deepEqual(frontier(graph, releasesFromSet(new Set(['a']))), ['b', 'c']);
    assert.deepEqual(frontier(graph, releasesFromSet(new Set(['a', 'b']))), ['c', 'd']);
  });

  it('3. everything releases: frontier and statusFindings are both empty', () => {
    const graph = makeGraph([
      makeNode({ id: 'a' }),
      makeNode({ id: 'b', depends_on: ['a'] }),
      makeNode({ id: 'm', malformed: true }),
      makeNode({ id: 'c', depends_on: ['b', 'm'] }),
    ]);
    const releases = () => true;

    assert.deepEqual(frontier(graph, releases), []);
    assert.deepEqual(statusFindings(graph, releases), []);
  });

  it('4. node depending only on missing id zz is on frontier while not releasing and ignored by statusFindings', () => {
    const graph = makeGraph([makeNode({ id: 'b', depends_on: ['zz'] })]);

    assert.deepEqual(frontier(graph, () => false), ['b']);
    assert.deepEqual(statusFindings(graph, () => false), []);
    assert.deepEqual(frontier(graph, releasesFromSet(new Set(['b']))), []);
    assert.deepEqual(statusFindings(graph, releasesFromSet(new Set(['b']))), []);
  });

  it('5. chain with missing root dependency: a depends on zz, b depends on a', () => {
    const graph = makeGraph([
      makeNode({ id: 'a', depends_on: ['zz'] }),
      makeNode({ id: 'b', depends_on: ['a'] }),
    ]);

    assert.deepEqual(frontier(graph, () => false), ['a']);
    assert.deepEqual(frontier(graph, releasesFromSet(new Set(['a']))), ['b']);
  });

  it('6. malformed root node m is never on frontier; dependent n waits until m releases', () => {
    const graph = makeGraph([
      makeNode({ id: 'm', malformed: true }),
      makeNode({ id: 'n', depends_on: ['m'] }),
    ]);

    assert.deepEqual(frontier(graph, () => false), []);
    assert.deepEqual(frontier(graph, releasesFromSet(new Set(['m']))), ['n']);
  });

  it('7. releasing node with unreleased dependency gives one ahead_of_dependency finding even when repeated', () => {
    const graph = makeGraph([
      makeNode({ id: 'dep', file: 'nodes/dep.yaml' }),
      makeNode({ id: 'child', depends_on: ['dep', 'dep'], file: 'nodes/child.yaml' }),
    ]);

    const findings = statusFindings(graph, releasesFromSet(new Set(['child'])));
    assertAheadFindings(findings, [{ nodes: ['child', 'dep'], file: 'nodes/child.yaml' }]);
  });

  it('8. statusFindings is ordered by node id ascending, then depends_on order', () => {
    const graph = makeGraph([
      makeNode({ id: 'a' }),
      makeNode({ id: 'm' }),
      makeNode({ id: 'z' }),
      makeNode({ id: 'n2', depends_on: ['z', 'a', 'z', 'm'], file: 'nodes/n2.yaml' }),
      makeNode({ id: 'n1', depends_on: ['m', 'a'], file: 'nodes/n1.yaml' }),
    ]);

    const findings = statusFindings(graph, releasesFromSet(new Set(['n1', 'n2'])));
    assertAheadFindings(findings, [
      { nodes: ['n1', 'm'], file: 'nodes/n1.yaml' },
      { nodes: ['n1', 'a'], file: 'nodes/n1.yaml' },
      { nodes: ['n2', 'z'], file: 'nodes/n2.yaml' },
      { nodes: ['n2', 'a'], file: 'nodes/n2.yaml' },
      { nodes: ['n2', 'm'], file: 'nodes/n2.yaml' },
    ]);
  });

  it('9. releases is only called with ids present in graph.nodes', () => {
    const graph = makeGraph([
      makeNode({ id: 'a', depends_on: ['missing1'] }),
      makeNode({ id: 'b', depends_on: ['a', 'missing2'] }),
      makeNode({ id: 'c', depends_on: ['missing3'] }),
    ]);

    const frontierCalls: string[] = [];
    frontier(graph, (id) => {
      frontierCalls.push(id);
      return id === 'a';
    });
    assert.ok(frontierCalls.length > 0);
    for (const id of frontierCalls) {
      assert.ok(graph.nodes.has(id), `frontier called releases with unknown id ${id}`);
    }

    const findingsCalls: string[] = [];
    statusFindings(graph, (id) => {
      findingsCalls.push(id);
      return id === 'b' || id === 'c';
    });
    assert.ok(findingsCalls.length > 0);
    for (const id of findingsCalls) {
      assert.ok(graph.nodes.has(id), `statusFindings called releases with unknown id ${id}`);
    }
  });

  it('self-dependency keeps a non-releasing node off the frontier', () => {
    const graph = makeGraph([
      makeNode({ id: 'a', depends_on: ['a'] }),
      makeNode({ id: 'b' }),
      makeNode({ id: 'c', depends_on: ['b', 'c'] }),
    ]);

    assert.deepEqual(frontier(graph, () => false), ['b']);
    assert.deepEqual(frontier(graph, releasesFromSet(new Set(['b']))), []);
    assert.deepEqual(statusFindings(graph, releasesFromSet(new Set(['a']))), []);
  });

  it('graph.unordered is not consulted by frontier', () => {
    const graph = makeGraph([
      makeNode({ id: 'a', depends_on: ['b'], file: 'nodes/a.yaml' }),
      makeNode({ id: 'b', depends_on: ['a'], file: 'nodes/b.yaml' }),
    ]);
    assert.deepEqual(graph.unordered, ['a', 'b']);

    const releases = releasesFromSet(new Set(['b']));
    assert.deepEqual(frontier(graph, releases), ['a']);
    assertAheadFindings(statusFindings(graph, releases), [
      { nodes: ['b', 'a'], file: 'nodes/b.yaml' },
    ]);
  });

  it('ascending order uses JavaScript default string order rather than localeCompare', () => {
    const frontierGraph = makeGraph([
      makeNode({ id: 'a2' }),
      makeNode({ id: 'a10' }),
      makeNode({ id: 'a' }),
      makeNode({ id: 'B' }),
    ]);
    assert.deepEqual(frontier(frontierGraph, () => false), ['B', 'a', 'a10', 'a2']);

    const findingsGraph = makeGraph([
      makeNode({ id: 'root' }),
      makeNode({ id: 'a2', depends_on: ['root'], file: 'nodes/a2.yaml' }),
      makeNode({ id: 'a10', depends_on: ['root'], file: 'nodes/a10.yaml' }),
      makeNode({ id: 'a', depends_on: ['root'], file: 'nodes/a.yaml' }),
      makeNode({ id: 'B', depends_on: ['root'], file: 'nodes/B.yaml' }),
    ]);
    const findings = statusFindings(
      findingsGraph,
      releasesFromSet(new Set(['B', 'a', 'a10', 'a2'])),
    );
    assertAheadFindings(findings, [
      { nodes: ['B', 'root'], file: 'nodes/B.yaml' },
      { nodes: ['a', 'root'], file: 'nodes/a.yaml' },
      { nodes: ['a10', 'root'], file: 'nodes/a10.yaml' },
      { nodes: ['a2', 'root'], file: 'nodes/a2.yaml' },
    ]);
  });

  it('empty graph produces empty frontier and empty statusFindings without calling releases', () => {
    const graph = makeGraph([]);
    const calls: string[] = [];
    const releases = (id: string) => {
      calls.push(id);
      return false;
    };

    assert.deepEqual(frontier(graph, releases), []);
    assert.deepEqual(statusFindings(graph, releases), []);
    assert.deepEqual(calls, []);
  });
});
```