=== FILE: src/node.test.ts ===
```ts
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterEach, describe, it } from 'node:test';
import { stringify } from 'yaml';
import { loadNodes, parseNode } from './node.ts';
import type { Finding, FindingKind, Node } from './types.ts';

function makeRawNode(overrides: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    id: 'n-auth',
    title: 'Implement authentication',
    why: 'Users need secure sessions',
    depends_on: ['n-db', 'n-config'],
    scope: 'src/auth/**',
    acceptance_criteria: [
      { id: 'ac-1', criterion: 'Login returns a session token' },
      { id: 'ac-2', criterion: 'Invalid passwords are rejected' },
    ],
    milestones: ['m1', 'm2'],
    ...overrides,
  };
}

function makeYaml(nodeData: unknown, extraTopLevel: Record<string, unknown> = {}): string {
  return stringify({ node: nodeData, ...extraTopLevel });
}

function makeExpectedNode(overrides: Partial<Node> = {}): Node {
  return {
    id: 'n-auth',
    title: 'Implement authentication',
    why: 'Users need secure sessions',
    depends_on: ['n-db', 'n-config'],
    scope: 'src/auth/**',
    acceptance_criteria: [
      { id: 'ac-1', criterion: 'Login returns a session token' },
      { id: 'ac-2', criterion: 'Invalid passwords are rejected' },
    ],
    milestones: ['m1', 'm2'],
    file: 'nodes/n-auth.yaml',
    malformed: false,
    ...overrides,
  };
}

function assertFinding(
  finding: Finding,
  expected: { kind: FindingKind; nodes: string[]; file: string; field?: string },
): void {
  assert.equal(finding.kind, expected.kind);
  assert.deepEqual(finding.nodes, expected.nodes);
  assert.equal(finding.file, expected.file);
  if (expected.field !== undefined) {
    assert.equal(finding.field, expected.field);
  }
  assert.equal(typeof finding.detail, 'string');
  assert.ok(finding.detail.length > 0);
}

describe('parseNode', () => {
  it('parses a complete valid node with every field, file unchanged, malformed false, and no findings', () => {
    const file = 'nodes/n-auth.yaml';
    const text = makeYaml(makeRawNode());

    const result = parseNode(text, file);

    assert.deepEqual(result.findings, []);
    assert.deepEqual(result.node, makeExpectedNode({ file, malformed: false }));
  });

  it('omits why with no finding and malformed false when why is absent', () => {
    const file = 'nodes/no-why.yaml';
    const raw = makeRawNode();
    delete raw.why;

    const result = parseNode(makeYaml(raw), file);

    assert.deepEqual(result.findings, []);
    assert.ok(result.node !== null);
    assert.equal(Object.hasOwn(result.node, 'why'), false);
    assert.equal(result.node.malformed, false);
    const expected = makeExpectedNode({ file, malformed: false });
    delete expected.why;
    assert.deepEqual(result.node, expected);
  });

  it('reports missing_field for absent title and still returns malformed node with empty title', () => {
    const file = 'nodes/no-title.yaml';
    const raw = makeRawNode();
    delete raw.title;

    const result = parseNode(makeYaml(raw), file);

    assert.equal(result.findings.length, 1);
    assertFinding(result.findings[0], {
      kind: 'missing_field',
      field: 'title',
      nodes: ['n-auth'],
      file,
    });
    assert.deepEqual(
      result.node,
      makeExpectedNode({ file, title: '', malformed: true }),
    );
  });

  it('returns null and reports missing_field for absent id while still reporting other problems with empty nodes', () => {
    const file = 'nodes/no-id.yaml';
    const raw = makeRawNode();
    delete raw.id;
    delete raw.title;

    const result = parseNode(makeYaml(raw), file);

    assert.equal(result.node, null);
    assert.equal(result.findings.length, 2);
    assertFinding(result.findings[0], {
      kind: 'missing_field',
      field: 'id',
      nodes: [],
      file,
    });
    assertFinding(result.findings[1], {
      kind: 'missing_field',
      field: 'title',
      nodes: [],
      file,
    });
  });

  it('returns null and reports missing_field when id is an empty string', () => {
    const file = 'nodes/empty-id.yaml';
    const text = makeYaml(makeRawNode({ id: '' }));

    const result = parseNode(text, file);

    assert.equal(result.node, null);
    assert.equal(result.findings.length, 1);
    assertFinding(result.findings[0], {
      kind: 'missing_field',
      field: 'id',
      nodes: [],
      file,
    });
  });

  it('returns null and reports wrong_type when id is a number or null', () => {
    const numFile = 'nodes/numeric-id.yaml';
    const numResult = parseNode(makeYaml(makeRawNode({ id: 42 })), numFile);

    assert.equal(numResult.node, null);
    assert.equal(numResult.findings.length, 1);
    assertFinding(numResult.findings[0], {
      kind: 'wrong_type',
      field: 'id',
      nodes: [],
      file: numFile,
    });

    const nullFile = 'nodes/null-id.yaml';
    const nullResult = parseNode(makeYaml(makeRawNode({ id: null })), nullFile);

    assert.equal(nullResult.node, null);
    assert.equal(nullResult.findings.length, 1);
    assertFinding(nullResult.findings[0], {
      kind: 'wrong_type',
      field: 'id',
      nodes: [],
      file: nullFile,
    });
  });

  it('returns null and one no_node finding when top-level node key is absent or holds a list or null', () => {
    const missingKeyFile = 'nodes/missing-node.yaml';
    const missingKeyResult = parseNode(stringify({ other: { id: 'n1' } }), missingKeyFile);
    assert.equal(missingKeyResult.node, null);
    assert.equal(missingKeyResult.findings.length, 1);
    assertFinding(missingKeyResult.findings[0], {
      kind: 'no_node',
      nodes: [],
      file: missingKeyFile,
    });

    const listNodeFile = 'nodes/list-node.yaml';
    const listNodeResult = parseNode(stringify({ node: ['a', 'b'] }), listNodeFile);
    assert.equal(listNodeResult.node, null);
    assert.equal(listNodeResult.findings.length, 1);
    assertFinding(listNodeResult.findings[0], {
      kind: 'no_node',
      nodes: [],
      file: listNodeFile,
    });

    const nullNodeFile = 'nodes/null-node.yaml';
    const nullNodeResult = parseNode('node:\n', nullNodeFile);
    assert.equal(nullNodeResult.node, null);
    assert.equal(nullNodeResult.findings.length, 1);
    assertFinding(nullNodeResult.findings[0], {
      kind: 'no_node',
      nodes: [],
      file: nullNodeFile,
    });
  });

  it('returns null and one unreadable finding for invalid YAML', () => {
    const file = 'nodes/broken.yaml';
    const result = parseNode('node: [unclosed', file);

    assert.equal(result.node, null);
    assert.equal(result.findings.length, 1);
    assertFinding(result.findings[0], {
      kind: 'unreadable',
      nodes: [],
      file,
    });
  });

  it('reports unknown_field for unknown keys inside node and at top level and excludes them from the returned node', () => {
    const file = 'nodes/unknown-keys.yaml';
    const text = makeYaml(
      makeRawNode({ status: 'accepted' }),
      { extra_top: 'ignored' },
    );

    const result = parseNode(text, file);

    assert.equal(result.findings.length, 2);
    assertFinding(result.findings[0], {
      kind: 'unknown_field',
      field: 'status',
      nodes: ['n-auth'],
      file,
    });
    assertFinding(result.findings[1], {
      kind: 'unknown_field',
      field: 'extra_top',
      nodes: ['n-auth'],
      file,
    });
    assert.ok(result.node !== null);
    assert.equal(result.node.malformed, true);
    assert.equal(Object.hasOwn(result.node, 'status'), false);
    assert.equal(Object.hasOwn(result.node, 'extra_top'), false);
    assert.deepEqual(result.node, makeExpectedNode({ file, malformed: true }));
  });

  it('reports wrong_type when depends_on is a single string and sets depends_on to an empty array', () => {
    const file = 'nodes/depends-string.yaml';
    const text = makeYaml(makeRawNode({ depends_on: 'setup' }));

    const result = parseNode(text, file);

    assert.equal(result.findings.length, 1);
    assertFinding(result.findings[0], {
      kind: 'wrong_type',
      field: 'depends_on',
      nodes: ['n-auth'],
      file,
    });
    assert.deepEqual(
      result.node,
      makeExpectedNode({ file, depends_on: [], malformed: true }),
    );
  });

  it('drops non-string items from depends_on without conversion and reports indexed wrong_type', () => {
    const file = 'nodes/depends-number-item.yaml';
    const text = makeYaml(makeRawNode({ depends_on: ['setup', 42] }));

    const result = parseNode(text, file);

    assert.equal(result.findings.length, 1);
    assertFinding(result.findings[0], {
      kind: 'wrong_type',
      field: 'depends_on[1]',
      nodes: ['n-auth'],
      file,
    });
    assert.deepEqual(
      result.node,
      makeExpectedNode({ file, depends_on: ['setup'], malformed: true }),
    );
  });

  it('preserves item order and repeated items in depends_on and milestones', () => {
    const file = 'nodes/order-and-dupes.yaml';
    const text = makeYaml(
      makeRawNode({
        depends_on: ['z-dep', 'a-dep', 'z-dep'],
        milestones: ['m2', 'm1', 'm2'],
      }),
    );

    const result = parseNode(text, file);

    assert.deepEqual(result.findings, []);
    assert.deepEqual(
      result.node,
      makeExpectedNode({
        file,
        depends_on: ['z-dep', 'a-dep', 'z-dep'],
        milestones: ['m2', 'm1', 'm2'],
        malformed: false,
      }),
    );
  });

  it('drops criteria with numeric id or wrong shape and strips extra keys on valid criteria', () => {
    const file = 'nodes/criteria.yaml';
    const text = makeYaml(
      makeRawNode({
        acceptance_criteria: [
          { id: 1, criterion: 'Numeric id must not be converted' },
          { id: 'c2', criterion: 'Valid with extra key', note: 'drop me' },
          'not-an-object',
          { id: '', criterion: 'Empty id is invalid' },
          { id: 'c5', criterion: 99 },
        ],
      }),
    );

    const result = parseNode(text, file);

    assert.equal(result.findings.length, 5);
    assertFinding(result.findings[0], {
      kind: 'wrong_type',
      field: 'acceptance_criteria[0]',
      nodes: ['n-auth'],
      file,
    });
    assertFinding(result.findings[1], {
      kind: 'unknown_field',
      field: 'acceptance_criteria[1].note',
      nodes: ['n-auth'],
      file,
    });
    assertFinding(result.findings[2], {
      kind: 'wrong_type',
      field: 'acceptance_criteria[2]',
      nodes: ['n-auth'],
      file,
    });
    assertFinding(result.findings[3], {
      kind: 'wrong_type',
      field: 'acceptance_criteria[3]',
      nodes: ['n-auth'],
      file,
    });
    assertFinding(result.findings[4], {
      kind: 'wrong_type',
      field: 'acceptance_criteria[4]',
      nodes: ['n-auth'],
      file,
    });

    assert.ok(result.node !== null);
    assert.equal(result.node.malformed, true);
    assert.deepEqual(result.node.acceptance_criteria, [
      { id: 'c2', criterion: 'Valid with extra key' },
    ]);
    assert.equal(Object.hasOwn(result.node.acceptance_criteria[0], 'note'), false);
  });

  it('reports wrong_type for bare null why and bare null title keys', () => {
    const file = 'nodes/bare-nulls.yaml';
    const text = [
      'node:',
      '  id: n-nulls',
      '  title:',
      '  why:',
      '  depends_on: []',
      '  scope: src/',
      '  acceptance_criteria: []',
      '  milestones: []',
      '',
    ].join('\n');

    const result = parseNode(text, file);

    assert.equal(result.findings.length, 2);
    assertFinding(result.findings[0], {
      kind: 'wrong_type',
      field: 'title',
      nodes: ['n-nulls'],
      file,
    });
    assertFinding(result.findings[1], {
      kind: 'wrong_type',
      field: 'why',
      nodes: ['n-nulls'],
      file,
    });
    assert.ok(result.node !== null);
    assert.equal(result.node.title, '');
    assert.equal(Object.hasOwn(result.node, 'why'), false);
    assert.equal(result.node.malformed, true);
  });

  it('accepts empty lists and empty scope without findings', () => {
    const file = 'nodes/empties.yaml';
    const text = makeYaml(
      makeRawNode({
        depends_on: [],
        scope: '',
        acceptance_criteria: [],
        milestones: [],
      }),
    );

    const result = parseNode(text, file);

    assert.deepEqual(result.findings, []);
    assert.deepEqual(
      result.node,
      makeExpectedNode({
        file,
        depends_on: [],
        scope: '',
        acceptance_criteria: [],
        milestones: [],
        malformed: false,
      }),
    );
  });

  it('reports missing_field and wrong_type for scope and milestones', () => {
    const file = 'nodes/scope-milestones.yaml';
    const raw = makeRawNode({ milestones: ['m1', 7] });
    delete raw.scope;

    const result = parseNode(makeYaml(raw), file);

    assert.equal(result.findings.length, 2);
    assertFinding(result.findings[0], {
      kind: 'missing_field',
      field: 'scope',
      nodes: ['n-auth'],
      file,
    });
    assertFinding(result.findings[1], {
      kind: 'wrong_type',
      field: 'milestones[1]',
      nodes: ['n-auth'],
      file,
    });
    assert.deepEqual(
      result.node,
      makeExpectedNode({ file, scope: '', milestones: ['m1'], malformed: true }),
    );
  });

  it('emits findings in the contract order regardless of YAML key order', () => {
    const file = 'nodes/order-known-id.yaml';
    const text = [
      'top_first: 1',
      'node:',
      '  zebra_extra: true',
      '  milestones: not-a-list',
      '  acceptance_criteria:',
      '    - id: 1',
      '      criterion: bad',
      '  scope: 123',
      '  depends_on: single-string',
      '  why: 42',
      '  title: 99',
      '  alpha_extra: false',
      '  id: n-order',
      'top_second: 2',
      '',
    ].join('\n');

    const result = parseNode(text, file);

    assert.ok(result.node !== null);
    assert.equal(result.node.malformed, true);
    assert.deepEqual(
      result.findings.map((finding) => [finding.kind, finding.field]),
      [
        ['wrong_type', 'title'],
        ['wrong_type', 'why'],
        ['wrong_type', 'depends_on'],
        ['wrong_type', 'scope'],
        ['wrong_type', 'acceptance_criteria[0]'],
        ['wrong_type', 'milestones'],
        ['unknown_field', 'zebra_extra'],
        ['unknown_field', 'alpha_extra'],
        ['unknown_field', 'top_first'],
        ['unknown_field', 'top_second'],
      ],
    );
    for (const finding of result.findings) {
      assert.deepEqual(finding.nodes, ['n-order']);
      assert.equal(finding.file, file);
    }

    const noIdFile = 'nodes/order-missing-id.yaml';
    const noIdText = [
      'top_extra: 1',
      'node:',
      '  inner_extra: true',
      '  milestones: []',
      '  acceptance_criteria: []',
      '  scope: s',
      '  depends_on: []',
      '  id: 100',
      '',
    ].join('\n');

    const noIdResult = parseNode(noIdText, noIdFile);

    assert.equal(noIdResult.node, null);
    assert.deepEqual(
      noIdResult.findings.map((finding) => [finding.kind, finding.field]),
      [
        ['wrong_type', 'id'],
        ['missing_field', 'title'],
        ['unknown_field', 'inner_extra'],
        ['unknown_field', 'top_extra'],
      ],
    );
    for (const finding of noIdResult.findings) {
      assert.deepEqual(finding.nodes, []);
      assert.equal(finding.file, noIdFile);
    }
  });
});

describe('loadNodes', () => {
  const tempDirs: string[] = [];

  function createTempDir(): string {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'gdad-'));
    tempDirs.push(dir);
    return dir;
  }

  afterEach(() => {
    for (const dir of tempDirs) {
      fs.rmSync(dir, { recursive: true, force: true });
    }
    tempDirs.length = 0;
  });

  it('reads .yaml and .yml files in ascending JS string order, ignores .md and subdirectories, sets file paths, and keeps findings from bad files', () => {
    const dir = createTempDir();

    // 'B-first.yaml' sorts before 'a-second.yml' under JS default string order ('B' < 'a').
    fs.writeFileSync(
      path.join(dir, 'B-first.yaml'),
      makeYaml(makeRawNode({ id: 'n-b', title: 'First by ASCII' })),
    );
    fs.writeFileSync(
      path.join(dir, 'a-second.yml'),
      makeYaml(makeRawNode({ id: 'n-a', title: 'Second by ASCII' })),
    );
    fs.writeFileSync(
      path.join(dir, 'c-broken.yaml'),
      'node: [unclosed',
    );
    fs.writeFileSync(
      path.join(dir, 'd-malformed.yml'),
      makeYaml(makeRawNode({ id: 'n-d', title: 123 })),
    );
    fs.writeFileSync(path.join(dir, 'README.md'), '# ignored');

    const nestedDir = path.join(dir, 'nested');
    fs.mkdirSync(nestedDir);
    fs.writeFileSync(
      path.join(nestedDir, 'ignored.yaml'),
      makeYaml(makeRawNode({ id: 'n-nested' })),
    );

    const result = loadNodes(dir);

    assert.deepEqual(
      result.nodes.map((node) => node.id),
      ['n-b', 'n-a', 'n-d'],
    );
    assert.deepEqual(
      result.nodes.map((node) => node.file),
      [
        path.join(dir, 'B-first.yaml'),
        path.join(dir, 'a-second.yml'),
        path.join(dir, 'd-malformed.yml'),
      ],
    );
    assert.equal(result.nodes[0].malformed, false);
    assert.equal(result.nodes[1].malformed, false);
    assert.equal(result.nodes[2].malformed, true);

    assert.equal(result.findings.length, 2);
    assertFinding(result.findings[0], {
      kind: 'unreadable',
      nodes: [],
      file: path.join(dir, 'c-broken.yaml'),
    });
    assertFinding(result.findings[1], {
      kind: 'wrong_type',
      field: 'title',
      nodes: ['n-d'],
      file: path.join(dir, 'd-malformed.yml'),
    });
  });

  it('returns empty nodes and findings for an empty directory and throws on a missing directory', () => {
    const emptyDir = createTempDir();

    const emptyResult = loadNodes(emptyDir);
    assert.deepEqual(emptyResult, { nodes: [], findings: [] });

    const missingDir = path.join(emptyDir, 'does-not-exist');
    assert.throws(() => loadNodes(missingDir));
  });

  it('does not check duplicate ids across files', () => {
    const dir = createTempDir();

    fs.writeFileSync(
      path.join(dir, 'a.yaml'),
      makeYaml(makeRawNode({ id: 'dup-id', title: 'First' })),
    );
    fs.writeFileSync(
      path.join(dir, 'b.yaml'),
      makeYaml(makeRawNode({ id: 'dup-id', title: 'Second' })),
    );

    const result = loadNodes(dir);

    assert.deepEqual(result.findings, []);
    assert.equal(result.nodes.length, 2);
    assert.deepEqual(
      result.nodes.map((node) => [node.id, node.title, node.file]),
      [
        ['dup-id', 'First', path.join(dir, 'a.yaml')],
        ['dup-id', 'Second', path.join(dir, 'b.yaml')],
      ],
    );
  });

  it('reports one unreadable finding when a node file cannot be read', (t) => {
    const dir = createTempDir();
    const unreadablePath = path.join(dir, 'a-unreadable.yaml');
    const validPath = path.join(dir, 'b-valid.yaml');

    fs.writeFileSync(unreadablePath, makeYaml(makeRawNode({ id: 'n-secret' })));
    fs.writeFileSync(validPath, makeYaml(makeRawNode({ id: 'n-ok' })));
    fs.chmodSync(unreadablePath, 0o000);

    try {
      let readableAnyway = false;
      try {
        fs.readFileSync(unreadablePath, 'utf8');
        readableAnyway = true;
      } catch {
        readableAnyway = false;
      }
      if (readableAnyway) {
        t.skip('Filesystem ignores 0o000 permissions for the current user');
        return;
      }

      const result = loadNodes(dir);

      assert.deepEqual(
        result.nodes.map((node) => node.id),
        ['n-ok'],
      );
      assert.equal(result.findings.length, 1);
      assertFinding(result.findings[0], {
        kind: 'unreadable',
        nodes: [],
        file: unreadablePath,
      });
    } finally {
      fs.chmodSync(unreadablePath, 0o644);
    }
  });
});
```