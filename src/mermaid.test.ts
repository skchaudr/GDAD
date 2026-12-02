import assert from 'node:assert/strict';
import { test } from 'node:test';
import { toGraphJson } from './export.ts';
import { buildGraph } from './graph.ts';
import { renderMarkdown, renderMermaid } from './mermaid.ts';
import { derive } from './status.ts';
import type { JournalEvent, Node } from './types.ts';
import type { ViewInput } from './view.ts';

const node = (id: string, depends_on: string[] = [], extra: Partial<Node> = {}): Node => ({
  id, title: `T ${id}`, depends_on, scope: `s ${id}`, acceptance_criteria: [{ id: 'c1', criterion: 'works' }],
  milestones: [], file: `nodes/${id}.yaml`, malformed: false, ...extra,
});

function input(nodes: Node[], events: JournalEvent[] = []): ViewInput {
  const r = buildGraph(nodes);
  assert.ok(r.ok);
  const { statuses } = derive(nodes.map((n) => n.id), events, []);
  return { graph: r.graph, statuses, eligible: ['a'], activity: new Map(), findings: r.findings, now: new Date('2026-12-02T00:00:00Z') };
}

const defer: JournalEvent = { v: 1, type: 'decision', at: '2026-12-02T00:00:00Z', node: 'c', decision: 'defer', by: 'sab' };

test('mermaid: one box per node, edges dependency -> dependent, missing ids are not boxes', () => {
  const lines = renderMermaid(input([node('a'), node('b', ['a']), node('c', ['b', 'ghost', 'b'])], [defer]));
  assert.equal(lines[0], 'flowchart TD');
  assert.equal(lines.filter((l) => /^ {2}n\d+\["/.test(l)).length, 3);
  assert.deepEqual(lines.filter((l) => l.includes('-->')), ['  n0 --> n1', '  n1 --> n2']);
  assert.ok(!lines.join('\n').includes('ghost'));
  assert.ok(lines.includes('  class n2 deferred'));
  assert.ok(lines.includes('  class n0 eligible'));
});

test('mermaid: quotes and angle brackets in titles cannot break the diagram', () => {
  const text = renderMermaid(input([node('a', [], { title: 'say "hi" <b>' })])).join('\n');
  assert.ok(text.includes('say #quot;hi#quot; #lt;b#gt;'));
});

test('markdown: diagram fenced, one section per node with its detail', () => {
  const md = renderMarkdown(input([node('a'), node('b', ['a'])]));
  assert.ok(md.includes('```mermaid\nflowchart TD'));
  assert.ok(md.includes('## b\n\n```text\nb: T b'));
  assert.ok(md.includes('Eligible now: a'));
});

test('export: full node fields, layer, state, links only between existing nodes', () => {
  const g = toGraphJson(input([node('a'), node('b', ['a']), node('c', ['b', 'ghost'])], [defer]));
  assert.equal(g.gdad, 1);
  assert.deepEqual(g.links, [
    { source: 'a', target: 'b', relation: 'depends_on' },
    { source: 'b', target: 'c', relation: 'depends_on' },
  ]);
  const c = g.nodes.find((n) => n.id === 'c')!;
  assert.equal(c.state, 'deferred');
  assert.equal(c.layer, 2);
  assert.equal(c.decision?.decision, 'defer');
  assert.deepEqual(c.depends_on, ['b', 'ghost']);
  assert.equal(c.findings[0]?.kind, 'missing_dependency');
  assert.equal(g.nodes.find((n) => n.id === 'a')!.eligible, true);
  assert.deepEqual(g.nodes.find((n) => n.id === 'a')!.dependents, ['b']);
});
