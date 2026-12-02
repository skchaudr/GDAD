=== FILE: src/graph.test.ts ===
```ts
import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { buildGraph, dependenciesOf, dependentsOf } from './graph.ts';
import type { Finding, Graph, GraphResult, Node } from './types.ts';

function makeNode(
  id: string,
  overrides: Partial<Omit<Node, 'id'>> = {},
): Node {
  return {
    id,
    title: `Title for ${id}`,
    why: `Why for ${id}`,
    depends_on: [],
    scope: `Scope for ${id}`,
    acceptance_criteria: [{ id: 'c1', criterion: `Criterion for ${id}` }],
    milestones: ['m1'],
    file: `nodes/${id}.yaml`,
    malformed: false,
    ...overrides,
  };
}

function assertOk(result: GraphResult): { graph: Graph; findings: Finding[] } {
  assert.equal(result.ok, true);
  if (!result.ok) {
    assert.fail('Expected ok GraphResult');
  }
  return { graph: result.graph, findings: result.findings };
}

describe('buildGraph', () => {
  it('returns ok: false with a single duplicate_id finding and no other findings for duplicate ids', () => {
    const nodes: Node[] = [
      makeNode('dup', { file: 'nodes/first.yaml', depends_on: ['missing', 'dup'] }),
      makeNode('other', { file: 'nodes/other.yaml', depends_on: ['also_missing'] }),
      makeNode('dup', { file: 'nodes/second.yaml', depends_on: ['other'] }),
    ];

    const result = buildGraph(nodes);
    assert.equal(result.ok, false);
    if (result.ok) {
      assert.fail('Expected error GraphResult for duplicate ids');
    }

    assert.equal(result.findings.length, 1);
    const finding = result.findings[0];
    assert.ok(finding);
    assert.equal(finding.kind, 'duplicate_id');
    assert.deepEqual(finding.nodes, ['dup']);
    assert.equal(finding.file, 'nodes/first.yaml');

    const firstIndex = finding.detail.indexOf('nodes/first.yaml');
    const secondIndex = finding.detail.indexOf('nodes/second.yaml');
    assert.ok(firstIndex !== -1, 'detail should name the first claiming file');
    assert.ok(secondIndex > firstIndex, 'detail should name claiming files in input order');
  });

  it('orders multiple duplicate_id findings ascending by id and names all claiming files in input order', () => {
    const nodes: Node[] = [
      makeNode('z', { file: 'z-1.yaml' }),
      makeNode('a', { file: 'a-1.yaml' }),
      makeNode('z', { file: 'z-2.yaml' }),
      makeNode('a', { file: 'a-2.yaml' }),
      makeNode('a', { file: 'a-3.yaml' }),
    ];

    const result = buildGraph(nodes);
    assert.equal(result.ok, false);
    if (result.ok) {
      assert.fail('Expected error GraphResult for duplicate ids');
    }

    assert.equal(result.findings.length, 2);
    assert.deepEqual(
      result.findings.map((finding) => finding.kind),
      ['duplicate_id', 'duplicate_id'],
    );
    assert.deepEqual(
      result.findings.map((finding) => finding.nodes),
      [['a'], ['z']],
    );
    assert.equal(result.findings[0]?.file, 'a-1.yaml');
    assert.equal(result.findings[1]?.file, 'z-1.yaml');

    const aDetail = result.findings[0]?.detail ?? '';
    const a1 = aDetail.indexOf('a-1.yaml');
    const a2 = aDetail.indexOf('a-2.yaml');
    const a3 = aDetail.indexOf('a-3.yaml');
    assert.ok(a1 !== -1 && a2 > a1 && a3 > a2);

    const zDetail = result.findings[1]?.detail ?? '';
    const z1 = zDetail.indexOf('z-1.yaml');
    const z2 = zDetail.indexOf('z-2.yaml');
    assert.ok(z1 !== -1 && z2 > z1);
  });

  it('places a diamond DAG into expected layers with no unordered nodes', () => {
    const nodes: Node[] = [
      makeNode('d', { depends_on: ['c', 'b'] }),
      makeNode('b', { depends_on: ['a'] }),
      makeNode('c', { depends_on: ['a'] }),
      makeNode('a'),
    ];

    const { graph, findings } = assertOk(buildGraph(nodes));
    assert.deepEqual(findings, []);
    assert.deepEqual(graph.layers, [['a'], ['b', 'c'], ['d']]);
    assert.deepEqual(graph.unordered, []);
  });

  it('assigns each node to 1 + the highest layer among its existing dependencies', () => {
    const nodes: Node[] = [
      makeNode('a'),
      makeNode('b', { depends_on: ['a'] }),
      makeNode('c', { depends_on: ['a', 'b'] }),
    ];

    const { graph, findings } = assertOk(buildGraph(nodes));
    assert.deepEqual(findings, []);
    assert.deepEqual(graph.layers, [['a'], ['b'], ['c']]);
    assert.deepEqual(graph.unordered, []);
  });

  it('reports missing_dependency and ignores missing edges for placement and dependents', () => {
    const nodes: Node[] = [
      makeNode('a'),
      makeNode('b', { file: 'nodes/b.yaml', depends_on: ['a', 'zz'] }),
      makeNode('c', { file: 'nodes/c.yaml', depends_on: ['yy'] }),
    ];

    const { graph, findings } = assertOk(buildGraph(nodes));
    assert.equal(findings.length, 2);

    assert.equal(findings[0]?.kind, 'missing_dependency');
    assert.deepEqual(findings[0]?.nodes, ['b', 'zz']);
    assert.equal(findings[0]?.file, 'nodes/b.yaml');

    assert.equal(findings[1]?.kind, 'missing_dependency');
    assert.deepEqual(findings[1]?.nodes, ['c', 'yy']);
    assert.equal(findings[1]?.file, 'nodes/c.yaml');

    assert.deepEqual(graph.layers, [['a', 'c'], ['b']]);
    assert.deepEqual(graph.unordered, []);
    assert.equal(graph.dependents.has('zz'), false);
    assert.equal(graph.dependents.has('yy'), false);
  });

  it('reports self_dependency without a cycle finding and marks the node and its dependents unordered', () => {
    const nodes: Node[] = [
      makeNode('x', { file: 'nodes/x.yaml', depends_on: ['x'] }),
      makeNode('y', { depends_on: ['x'] }),
    ];

    const { graph, findings } = assertOk(buildGraph(nodes));
    assert.equal(findings.length, 1);
    assert.equal(findings[0]?.kind, 'self_dependency');
    assert.deepEqual(findings[0]?.nodes, ['x']);
    assert.equal(findings[0]?.file, 'nodes/x.yaml');

    assert.deepEqual(graph.layers, []);
    assert.deepEqual(graph.unordered, ['x', 'y']);
    assert.deepEqual(graph.dependents.get('x'), ['y']);
    assert.deepEqual(graph.dependents.get('y'), []);
  });

  it('reports one cycle finding per SCC ordered by smallest id and marks cycle dependents unordered without their own finding', () => {
    const nodes: Node[] = [
      // Three-node cycle: c -> d -> e -> c
      makeNode('e', { depends_on: ['c'] }),
      makeNode('c', { depends_on: ['d'] }),
      makeNode('d', { depends_on: ['e'] }),
      // Two-node cycle: a -> b -> a
      makeNode('b', { depends_on: ['a'] }),
      makeNode('a', { depends_on: ['b'] }),
      // Node depending on a cycle member
      makeNode('f', { depends_on: ['d'] }),
      // Independent valid node
      makeNode('ok'),
    ];

    const { graph, findings } = assertOk(buildGraph(nodes));
    assert.equal(findings.length, 2);

    assert.equal(findings[0]?.kind, 'cycle');
    assert.deepEqual(findings[0]?.nodes, ['a', 'b']);
    assert.equal(findings[0]?.file, undefined);
    assert.ok((findings[0]?.detail.length ?? 0) > 0);

    assert.equal(findings[1]?.kind, 'cycle');
    assert.deepEqual(findings[1]?.nodes, ['c', 'd', 'e']);
    assert.equal(findings[1]?.file, undefined);
    assert.ok((findings[1]?.detail.length ?? 0) > 0);

    assert.deepEqual(graph.layers, [['ok']]);
    assert.deepEqual(graph.unordered, ['a', 'b', 'c', 'd', 'e', 'f']);
  });

  it('collapses overlapping cycles into a single strongly connected component cycle finding', () => {
    const nodes: Node[] = [
      makeNode('a', { depends_on: ['b'] }),
      makeNode('b', { depends_on: ['a', 'c'] }),
      makeNode('c', { depends_on: ['b'] }),
    ];

    const { graph, findings } = assertOk(buildGraph(nodes));
    assert.equal(findings.length, 1);
    assert.equal(findings[0]?.kind, 'cycle');
    assert.deepEqual(findings[0]?.nodes, ['a', 'b', 'c']);
    assert.equal(findings[0]?.file, undefined);
    assert.deepEqual(graph.layers, []);
    assert.deepEqual(graph.unordered, ['a', 'b', 'c']);
  });

  it('treats depends_on as a set so repeated entries produce no finding and one dependents entry', () => {
    const nodes: Node[] = [
      makeNode('a'),
      makeNode('b', { depends_on: ['a', 'a', 'a'] }),
    ];

    const { graph, findings } = assertOk(buildGraph(nodes));
    assert.deepEqual(findings, []);
    assert.deepEqual(graph.dependents.get('a'), ['b']);
    assert.deepEqual(graph.dependents.get('b'), []);
    assert.deepEqual(graph.layers, [['a'], ['b']]);
  });

  it('iterates graph.nodes in ascending JS string order and builds complete sorted dependents', () => {
    const nodes: Node[] = [
      makeNode('a', { depends_on: ['B'] }),
      makeNode('z', { depends_on: ['B'] }),
      makeNode('B'),
      makeNode('m', { depends_on: ['B', 'a'] }),
    ];

    const { graph, findings } = assertOk(buildGraph(nodes));
    assert.deepEqual(findings, []);

    // Default JS string order places uppercase 'B' before lowercase 'a'.
    assert.deepEqual([...graph.nodes.keys()], ['B', 'a', 'm', 'z']);
    assert.equal(graph.dependents.size, 4);
    assert.deepEqual(graph.dependents.get('B'), ['a', 'm', 'z']);
    assert.deepEqual(graph.dependents.get('a'), ['m']);
    assert.deepEqual(graph.dependents.get('m'), []);
    assert.deepEqual(graph.dependents.get('z'), []);
  });

  it('orders missing_dependency and self_dependency by node id then depends_on order, followed by cycles', () => {
    const nodes: Node[] = [
      makeNode('z', { file: 'z.yaml', depends_on: ['m2', 'z', 'm1'] }),
      makeNode('d', { depends_on: ['c'] }),
      makeNode('c', { depends_on: ['d'] }),
      makeNode('a', { file: 'a.yaml', depends_on: ['m0'] }),
    ];

    const { findings } = assertOk(buildGraph(nodes));
    assert.deepEqual(
      findings.map((finding) => ({ kind: finding.kind, nodes: finding.nodes })),
      [
        { kind: 'missing_dependency', nodes: ['a', 'm0'] },
        { kind: 'missing_dependency', nodes: ['z', 'm2'] },
        { kind: 'self_dependency', nodes: ['z'] },
        { kind: 'missing_dependency', nodes: ['z', 'm1'] },
        { kind: 'cycle', nodes: ['c', 'd'] },
      ],
    );
  });

  it('places every node exactly once across layers and unordered in a mixed graph with no empty layers', () => {
    const nodes: Node[] = [
      makeNode('root1'),
      makeNode('root2', { depends_on: ['ghost'] }),
      makeNode('mid', { depends_on: ['root1', 'root2'] }),
      makeNode('leaf', { depends_on: ['mid'] }),
      makeNode('self', { depends_on: ['self'] }),
      makeNode('after_self', { depends_on: ['self', 'root1'] }),
      makeNode('cyc1', { depends_on: ['cyc2', 'root1'] }),
      makeNode('cyc2', { depends_on: ['cyc1'] }),
      makeNode('after_cyc', { depends_on: ['cyc2'] }),
    ];

    const { graph } = assertOk(buildGraph(nodes));
    for (const layer of graph.layers) {
      assert.ok(layer.length > 0, 'no layer should be empty');
    }

    const placed = [...graph.layers.flat(), ...graph.unordered];
    assert.equal(placed.length, nodes.length);
    assert.deepEqual(
      [...placed].sort(),
      nodes.map((node) => node.id).sort(),
    );
    assert.equal(new Set(placed).size, nodes.length);
  });

  it('returns empty graph structures and no findings for empty input', () => {
    const { graph, findings } = assertOk(buildGraph([]));
    assert.equal(graph.nodes.size, 0);
    assert.equal(graph.dependents.size, 0);
    assert.deepEqual(graph.layers, []);
    assert.deepEqual(graph.unordered, []);
    assert.deepEqual(findings, []);
  });

  it('does not mutate the input array or any input node', () => {
    const nodes: Node[] = [
      makeNode('c', { depends_on: ['b', 'a', 'b', 'missing'] }),
      makeNode('a'),
      makeNode('b', { depends_on: ['a'] }),
      makeNode('x', { depends_on: ['y'] }),
      makeNode('y', { depends_on: ['x'] }),
    ];
    const snapshot = structuredClone(nodes);

    assertOk(buildGraph(nodes));
    assert.deepEqual(nodes, snapshot);
  });

  it('places a malformed node like any other node without extra findings', () => {
    const nodes: Node[] = [
      makeNode('a', { malformed: true }),
      makeNode('b', { depends_on: ['a'] }),
      makeNode('c', { depends_on: ['b'], malformed: true }),
    ];

    const { graph, findings } = assertOk(buildGraph(nodes));
    assert.deepEqual(findings, []);
    assert.equal(graph.nodes.get('a')?.malformed, true);
    assert.equal(graph.nodes.get('c')?.malformed, true);
    assert.deepEqual(graph.layers, [['a'], ['b'], ['c']]);
    assert.deepEqual(graph.unordered, []);
    assert.deepEqual(graph.dependents.get('a'), ['b']);
    assert.deepEqual(graph.dependents.get('b'), ['c']);
    assert.deepEqual(dependenciesOf(graph, 'c'), ['a', 'b']);
    assert.deepEqual(dependentsOf(graph, 'a'), ['b', 'c']);
  });
});

describe('dependenciesOf and dependentsOf', () => {
  it('computes transitive sorted dependencies and dependents, excludes self, terminates on cycles, and returns [] for unknown ids', () => {
    const nodes: Node[] = [
      makeNode('base'),
      makeNode('mid', { depends_on: ['base', 'missing'] }),
      makeNode('top', { depends_on: ['mid'] }),
      makeNode('cyc_a', { depends_on: ['cyc_b', 'base'] }),
      makeNode('cyc_b', { depends_on: ['cyc_a'] }),
      makeNode('after_cyc', { depends_on: ['cyc_a'] }),
      makeNode('self', { depends_on: ['self'] }),
    ];

    const { graph } = assertOk(buildGraph(nodes));

    assert.deepEqual(dependenciesOf(graph, 'top'), ['base', 'mid']);
    assert.deepEqual(dependenciesOf(graph, 'base'), []);
    assert.deepEqual(dependentsOf(graph, 'base'), ['after_cyc', 'cyc_a', 'cyc_b', 'mid', 'top']);
    assert.deepEqual(dependentsOf(graph, 'top'), []);

    // Cycles terminate and exclude the queried node itself.
    assert.deepEqual(dependenciesOf(graph, 'cyc_a'), ['base', 'cyc_b']);
    assert.deepEqual(dependentsOf(graph, 'cyc_a'), ['after_cyc', 'cyc_b']);
    assert.deepEqual(dependenciesOf(graph, 'after_cyc'), ['base', 'cyc_a', 'cyc_b']);

    // Self-dependency excludes the node itself.
    assert.deepEqual(dependenciesOf(graph, 'self'), []);
    assert.deepEqual(dependentsOf(graph, 'self'), []);

    // Unknown ids (including missing dependency targets) return [].
    assert.deepEqual(dependenciesOf(graph, 'unknown'), []);
    assert.deepEqual(dependentsOf(graph, 'unknown'), []);
    assert.deepEqual(dependenciesOf(graph, 'missing'), []);
    assert.deepEqual(dependentsOf(graph, 'missing'), []);
  });
});
```