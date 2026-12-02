=== FILE: src/view.test.ts ===
```ts
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import type {
  Activity,
  ActivityState,
  AttemptResult,
  Decision,
  Finding,
  Graph,
  Node,
  NodeStatus,
  Receipt,
} from './types.ts';
import {
  findingLine,
  findingsBlock,
  renderDetail,
  renderSummary,
  type ViewInput,
} from './view.ts';

const NOW = new Date('2026-12-02T10:00:00Z');

function makeNode(id: string, overrides: Partial<Omit<Node, 'id'>> = {}): Node {
  return {
    id,
    title: `Build ${id}`,
    depends_on: [],
    scope: `Scope for ${id}`,
    acceptance_criteria: [],
    milestones: [],
    file: `nodes/${id}.yaml`,
    malformed: false,
    ...overrides,
  };
}

function makeStatus(id: string, overrides: Partial<Omit<NodeStatus, 'id'>> = {}): NodeStatus {
  const state = overrides.state ?? 'not_started';
  return {
    id,
    state,
    attempts: 0,
    provisional: state !== 'accepted',
    ...overrides,
  };
}

function makeGraph(nodeList: Node[], layers: string[][], unordered: string[] = []): Graph {
  const sorted = [...nodeList].sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  const nodes = new Map<string, Node>();
  const dependents = new Map<string, string[]>();
  for (const node of sorted) {
    nodes.set(node.id, node);
    dependents.set(node.id, []);
  }
  for (const node of sorted) {
    const seen = new Set<string>();
    for (const dep of node.depends_on) {
      if (seen.has(dep)) continue;
      seen.add(dep);
      const list = dependents.get(dep);
      if (list) list.push(node.id);
    }
  }
  return { nodes, dependents, layers, unordered };
}

function makeStatuses(list: NodeStatus[]): ReadonlyMap<string, NodeStatus> {
  const map = new Map<string, NodeStatus>();
  for (const status of list) {
    map.set(status.id, status);
  }
  return map;
}

describe('findingLine', () => {
  it('formats findings with file, with file and line, and without file', () => {
    const withFile: Finding = {
      kind: 'missing_dependency',
      nodes: ['b', 'zz'],
      file: 'nodes/b.yaml',
      detail: 'b depends on zz, which has no node',
    };
    const withFileAndLine: Finding = {
      kind: 'bad_record',
      nodes: ['a'],
      file: 'journal.jsonl',
      line: 14,
      detail: 'malformed JSON line',
    };
    const withoutFile: Finding = {
      kind: 'cycle',
      nodes: ['a', 'b'],
      detail: 'dependency cycle between a and b',
    };

    assert.equal(
      findingLine(withFile),
      '  ! missing_dependency [b, zz] b depends on zz, which has no node (nodes/b.yaml)',
    );
    assert.equal(
      findingLine(withFileAndLine),
      '  ! bad_record [a] malformed JSON line (journal.jsonl:14)',
    );
    assert.equal(
      findingLine(withoutFile),
      '  ! cycle [a, b] dependency cycle between a and b',
    );
  });
});

describe('findingsBlock', () => {
  it('returns only the count header when empty', () => {
    assert.deepEqual(findingsBlock([]), ['Findings: 0']);
  });

  it('lists findings in the given order after the count header', () => {
    const findings: Finding[] = [
      {
        kind: 'unknown_field',
        nodes: ['b'],
        file: 'nodes/b.yaml',
        field: 'priority',
        detail: 'unknown field priority',
      },
      {
        kind: 'cycle',
        nodes: ['a', 'b'],
        detail: 'dependency cycle',
      },
    ];

    assert.deepEqual(findingsBlock(findings), [
      'Findings: 2',
      '  ! unknown_field [b] unknown field priority (nodes/b.yaml)',
      '  ! cycle [a, b] dependency cycle',
    ]);
  });
});

describe('renderSummary', () => {
  it('renders a diamond graph with active node, eligible frontier, and one finding', () => {
    const nodeA = makeNode('a');
    const nodeB = makeNode('b', { depends_on: ['a'] });
    const nodeC = makeNode('c', { depends_on: ['a'] });
    const nodeD = makeNode('d', { depends_on: ['b', 'c'] });
    const graph = makeGraph([nodeA, nodeB, nodeC, nodeD], [['a'], ['b', 'c'], ['d']]);

    const statuses = makeStatuses([
      makeStatus('a', { state: 'accepted', attempts: 1, attempt: 'att-1', executor: 'claude' }),
      makeStatus('b', {
        state: 'running',
        attempts: 1,
        attempt: 'att-1',
        executor: 'claude',
        lastEventAt: '2026-12-02T09:59:15Z',
      }),
      makeStatus('c', { state: 'not_started' }),
      makeStatus('d', { state: 'not_started' }),
    ]);

    const activity = new Map<string, ActivityState>([['b', 'writing']]);
    const findings: Finding[] = [
      {
        kind: 'orphan_record',
        nodes: ['b'],
        file: 'journal.jsonl',
        line: 7,
        detail: 'result for unknown attempt att-0',
      },
    ];

    const input: ViewInput = {
      graph,
      statuses,
      eligible: ['c'],
      activity,
      findings,
      now: NOW,
    };

    assert.deepEqual(renderSummary(input), [
      'Nodes: 4',
      '  a  accepted  Build a',
      '  b  running  Build b  [depends on: a]',
      '  c  not_started  Build c  [depends on: a]',
      '  d  not_started  Build d  [depends on: b, c]',
      'Depth:',
      '  1: a',
      '  2: b, c',
      '  3: d',
      'Eligible now: c',
      'Active:',
      '  b  att-1  claude  writing  last event 45s ago',
      'Findings: 1',
      '  ! orphan_record [b] result for unknown attempt att-0 (journal.jsonl:7)',
    ]);
  });

  it('renders unordered nodes, malformed suffix, empty title fallback, and omits Active when none are running', () => {
    const nodeA = makeNode('a', { title: '', malformed: true });
    const nodeB = makeNode('b', { depends_on: ['b'] });
    const graph = makeGraph([nodeA, nodeB], [['a']], ['b']);

    const statuses = makeStatuses([
      makeStatus('a', { state: 'not_started' }),
      makeStatus('b', { state: 'not_started' }),
    ]);

    const input: ViewInput = {
      graph,
      statuses,
      eligible: [],
      activity: new Map(),
      findings: [],
      now: NOW,
    };

    const lines = renderSummary(input);
    assert.deepEqual(lines, [
      'Nodes: 2',
      '  a  not_started  (no title)  (malformed)',
      '  b  not_started  Build b  [depends on: b]',
      'Depth:',
      '  1: a',
      'Unordered: b',
      'Eligible now: (none)',
      'Findings: 0',
    ]);
    assert.equal(lines.includes('Active:'), false);
  });

  it('renders an empty graph summary', () => {
    const graph = makeGraph([], [], []);
    const input: ViewInput = {
      graph,
      statuses: new Map(),
      eligible: [],
      activity: new Map(),
      findings: [],
      now: NOW,
    };

    assert.deepEqual(renderSummary(input), [
      'Nodes: 0',
      'Depth:',
      '  (none)',
      'Eligible now: (none)',
      'Findings: 0',
    ]);
  });

  it('deduplicates dependencies preserving depends_on order and sorts active nodes ascending', () => {
    const nodeA = makeNode('a');
    const nodeB = makeNode('b');
    const nodeC = makeNode('c', { depends_on: ['b', 'a', 'b'] });
    const graph = makeGraph([nodeA, nodeB, nodeC], [['a', 'b'], ['c']]);

    const statuses = makeStatuses([
      makeStatus('a', {
        state: 'running',
        attempts: 1,
        attempt: 'att-1',
        executor: 'codex',
        lastEventAt: '2026-12-02T09:57:00Z',
      }),
      makeStatus('b', { state: 'not_started' }),
      makeStatus('c', {
        state: 'running',
        attempts: 2,
        attempt: 'att-2',
        executor: 'claude',
        lastEventAt: '2026-12-02T09:59:15Z',
      }),
    ]);

    const activity = new Map<string, ActivityState>([
      ['c', 'thinking'],
      ['a', 'writing'],
    ]);

    const input: ViewInput = {
      graph,
      statuses,
      eligible: ['b'],
      activity,
      findings: [],
      now: NOW,
    };

    assert.deepEqual(renderSummary(input), [
      'Nodes: 3',
      '  a  running  Build a',
      '  b  not_started  Build b',
      '  c  running  Build c  [depends on: b, a]',
      'Depth:',
      '  1: a, b',
      '  2: c',
      'Eligible now: b',
      'Active:',
      '  a  att-1  codex  writing  last event 3m ago',
      '  c  att-2  claude  thinking  last event 45s ago',
      'Findings: 0',
    ]);
  });
});

describe('renderDetail', () => {
  it('renders full detail with why, attempt, result, receipt findings, last activity, and decision note', () => {
    const nodeA = makeNode('a');
    const nodeB = makeNode('b', {
      title: 'Build b',
      why: 'Unblocks downstream packaging',
      depends_on: ['a'],
      scope: 'Implement the b module',
      acceptance_criteria: [
        { id: 'ac-1', criterion: 'Exports buildB' },
        { id: 'ac-2', criterion: 'Handles empty input' },
      ],
      milestones: ['Scaffold module', 'Pass unit tests'],
    });
    const nodeD = makeNode('d', { depends_on: ['b'] });
    const graph = makeGraph([nodeA, nodeB, nodeD], [['a'], ['b'], ['d']]);

    const result: AttemptResult = {
      v: 1,
      at: '2026-12-02T09:30:00Z',
      node: 'b',
      attempt: 'att-2',
      type: 'attempt_result',
      outcome: 'reached',
      commit: 'abc1234',
      detail: 'All tests pass',
    };
    const receipt: Receipt = {
      v: 1,
      node: 'b',
      attempt: 'att-2',
      commit: 'abc1234',
      verdict: 'pass',
      evaluator: 'eval-bot',
      at: '2026-12-02T09:40:00Z',
      findings: [
        { criterion: 'ac-1', detail: 'Verified export' },
        { detail: 'No regressions detected' },
      ],
      file: 'receipts/b-att-2.json',
    };
    const lastActivity: Activity = {
      v: 1,
      at: '2026-12-02T09:29:00Z',
      node: 'b',
      attempt: 'att-2',
      type: 'activity',
      kind: 'write',
      detail: 'Updated src/b.ts',
    };
    const decision: Decision = {
      v: 1,
      at: '2026-12-02T09:50:00Z',
      node: 'b',
      attempt: 'att-2',
      type: 'decision',
      decision: 'accept',
      by: 'sab',
      note: 'Looks clean',
    };

    const statuses = makeStatuses([
      makeStatus('a', { state: 'accepted' }),
      makeStatus('b', {
        state: 'accepted',
        attempts: 2,
        attempt: 'att-2',
        executor: 'claude',
        result,
        receipt,
        lastActivity,
        decision,
        lastEventAt: '2026-12-02T09:50:00Z',
        provisional: false,
      }),
      makeStatus('d', { state: 'not_started' }),
    ]);

    const input: ViewInput = {
      graph,
      statuses,
      eligible: ['d'],
      activity: new Map(),
      findings: [],
      now: NOW,
    };

    assert.deepEqual(renderDetail('b', input), [
      'b: Build b',
      'Why: Unblocks downstream packaging',
      'Scope: Implement the b module',
      'Depends on: a',
      'Depended on by: d',
      'Status: accepted',
      'Provisional: no',
      'Eligible now: no',
      'Attempt: att-2 (2 total), executor claude',
      'Result: reached abc1234: All tests pass',
      'Receipt: pass by eval-bot on abc1234 at 2026-12-02T09:40:00Z',
      '  - [ac-1] Verified export',
      '  - No regressions detected',
      'Last activity: write at 2026-12-02T09:29:00Z: Updated src/b.ts',
      'Decision: accept by sab at 2026-12-02T09:50:00Z',
      '  Note: Looks clean',
      'Acceptance criteria:',
      '  ac-1  Exports buildB',
      '  ac-2  Handles empty input',
      'Milestones:',
      '  - Scaffold module',
      '  - Pass unit tests',
      'Findings: 0',
    ]);
  });

  it('renders a not_started node with no attempt lines, provisional yes, and dependents', () => {
    const nodeA = makeNode('a');
    const nodeB = makeNode('b', { depends_on: ['a'] });
    const nodeC = makeNode('c', { depends_on: ['a'] });
    const graph = makeGraph([nodeA, nodeB, nodeC], [['a'], ['b', 'c']]);

    const statuses = makeStatuses([
      makeStatus('a', { state: 'not_started' }),
      makeStatus('b', { state: 'not_started' }),
      makeStatus('c', { state: 'not_started' }),
    ]);

    const input: ViewInput = {
      graph,
      statuses,
      eligible: ['a'],
      activity: new Map(),
      findings: [],
      now: NOW,
    };

    const lines = renderDetail('a', input);
    assert.deepEqual(lines, [
      'a: Build a',
      'Scope: Scope for a',
      'Depends on: (none)',
      'Depended on by: b, c',
      'Status: not_started',
      'Provisional: yes',
      'Eligible now: yes',
      'Acceptance criteria:',
      '  (none)',
      'Milestones:',
      '  (none)',
      'Findings: 0',
    ]);
    for (const prefix of ['Attempt:', 'Result:', 'Receipt:', 'Decision:', 'Activity:', 'Last activity:']) {
      assert.equal(lines.some((line) => line.startsWith(prefix)), false);
    }
  });

  it('renders a deferred node with a decision and no attempt', () => {
    const nodeA = makeNode('a');
    const graph = makeGraph([nodeA], [['a']]);

    const decision: Decision = {
      v: 1,
      at: '2026-12-02T09:00:00Z',
      node: 'a',
      type: 'decision',
      decision: 'defer',
      by: 'sab',
    };

    const statuses = makeStatuses([
      makeStatus('a', {
        state: 'deferred',
        attempts: 0,
        decision,
        provisional: true,
      }),
    ]);

    const input: ViewInput = {
      graph,
      statuses,
      eligible: [],
      activity: new Map(),
      findings: [],
      now: NOW,
    };

    const lines = renderDetail('a', input);
    assert.equal(lines.some((line) => line.startsWith('Attempt:')), false);
    assert.ok(lines.includes('Status: deferred'));
    assert.ok(lines.includes('Decision: defer by sab at 2026-12-02T09:00:00Z'));
    assert.equal(lines.some((line) => line.startsWith('  Note:')), false);
  });

  it('includes only findings whose nodes list contains the requested id', () => {
    const nodeA = makeNode('a');
    const nodeB = makeNode('b', { depends_on: ['a'] });
    const graph = makeGraph([nodeA, nodeB], [['a'], ['b']]);

    const statuses = makeStatuses([
      makeStatus('a', { state: 'not_started' }),
      makeStatus('b', { state: 'not_started' }),
    ]);

    const findings: Finding[] = [
      { kind: 'unknown_field', nodes: ['a'], file: 'nodes/a.yaml', detail: 'extra field on a' },
      { kind: 'ahead_of_dependency', nodes: ['b', 'a'], detail: 'b ahead of a' },
      { kind: 'missing_dependency', nodes: ['b', 'zz'], file: 'nodes/b.yaml', detail: 'b missing zz' },
      { kind: 'unreadable', nodes: [], file: 'nodes/broken.yaml', detail: 'invalid YAML' },
    ];

    const input: ViewInput = {
      graph,
      statuses,
      eligible: ['a'],
      activity: new Map(),
      findings,
      now: NOW,
    };

    const lines = renderDetail('b', input);
    const findingsIndex = lines.indexOf('Findings: 2');
    assert.notEqual(findingsIndex, -1);
    assert.deepEqual(lines.slice(findingsIndex), [
      'Findings: 2',
      '  ! ahead_of_dependency [b, a] b ahead of a',
      '  ! missing_dependency [b, zz] b missing zz (nodes/b.yaml)',
    ]);
  });

  it('renders activity line for a running node and malformed marker when malformed', () => {
    const nodeA = makeNode('a', { title: '', malformed: true });
    const graph = makeGraph([nodeA], [['a']]);

    const lastActivity: Activity = {
      v: 1,
      at: '2026-12-02T09:57:00Z',
      node: 'a',
      attempt: 'att-1',
      type: 'activity',
      kind: 'read',
    };

    const statuses = makeStatuses([
      makeStatus('a', {
        state: 'running',
        attempts: 1,
        attempt: 'att-1',
        executor: 'claude',
        lastActivity,
        lastEventAt: '2026-12-02T09:57:00Z',
      }),
    ]);

    const input: ViewInput = {
      graph,
      statuses,
      eligible: [],
      activity: new Map<string, ActivityState>([['a', 'thinking']]),
      findings: [],
      now: NOW,
    };

    const lines = renderDetail('a', input);
    assert.equal(lines[0], 'a: (no title)');
    assert.ok(lines.includes('Malformed: yes'));
    assert.ok(lines.includes('Activity: thinking, last event 3m ago'));
    assert.ok(lines.includes('Last activity: read at 2026-12-02T09:57:00Z'));
  });

  it('renders blocked result without commit and with optional detail', () => {
    const nodeA = makeNode('a');
    const graph = makeGraph([nodeA], [['a']]);

    const blockedWithDetail: AttemptResult = {
      v: 1,
      at: '2026-12-02T09:45:00Z',
      node: 'a',
      attempt: 'att-1',
      type: 'attempt_result',
      outcome: 'blocked',
      detail: 'Missing API schema',
    };

    const input: ViewInput = {
      graph,
      statuses: makeStatuses([
        makeStatus('a', {
          state: 'blocked',
          attempts: 1,
          attempt: 'att-1',
          executor: 'claude',
          result: blockedWithDetail,
          lastEventAt: '2026-12-02T09:45:00Z',
        }),
      ]),
      eligible: [],
      activity: new Map(),
      findings: [],
      now: NOW,
    };

    const lines = renderDetail('a', input);
    assert.ok(lines.includes('Result: blocked: Missing API schema'));
  });
});
```