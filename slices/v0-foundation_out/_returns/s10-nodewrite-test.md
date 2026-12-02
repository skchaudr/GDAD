=== FILE: src/nodewrite.test.ts ===
```ts
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterEach, beforeEach, describe, it } from 'node:test';
import { parse } from 'yaml';
import { parseNode } from './node.ts';
import { renderNode, validateNodeInput, writeNode } from './nodewrite.ts';
import type { NodeInput } from './types.ts';

function makeNodeInput(overrides: Partial<NodeInput> = {}): NodeInput {
  const base: NodeInput = {
    id: 'auth-login',
    title: 'Implement login flow',
    depends_on: ['core-session'],
    scope: 'Add email and password login endpoint with session cookie issuance.',
    acceptance_criteria: [
      { id: 'ac-1', criterion: 'Valid credentials return 200 and set session cookie.' },
      { id: 'ac-2', criterion: 'Invalid credentials return 401.' },
    ],
    milestones: ['m1'],
  };
  return { ...base, ...overrides };
}

describe('nodewrite', () => {
  let tempDir: string;

  beforeEach(() => {
    tempDir = fs.mkdtempSync(path.join(os.tmpdir(), 'gdad-'));
  });

  afterEach(() => {
    fs.rmSync(tempDir, { recursive: true, force: true });
  });

  it('validates and writes a valid node input to <dir>/<id>.yaml', () => {
    const input = makeNodeInput({ id: 'Node_1.0-alpha' });

    assert.deepEqual(validateNodeInput(input), []);

    const result = writeNode(tempDir, input);
    const expectedFile = path.join(tempDir, 'Node_1.0-alpha.yaml');

    assert.deepEqual(result, { ok: true, file: expectedFile });
    assert.equal(fs.existsSync(expectedFile), true);
    assert.equal(fs.readFileSync(expectedFile, 'utf8'), renderNode(input));
  });

  it('round-trips an input with why through parseNode with no findings', () => {
    const input = makeNodeInput({
      why: 'Users need a reliable way to sign in.',
    });
    const filePath = path.join(tempDir, `${input.id}.yaml`);

    const rendered = renderNode(input);
    const parsed = parseNode(rendered, filePath);

    assert.deepEqual(parsed.findings, []);
    assert.deepEqual(parsed.node, {
      ...input,
      file: filePath,
      malformed: false,
    });
  });

  it('round-trips an input without why through parseNode with no findings', () => {
    const input = makeNodeInput();
    const filePath = path.join(tempDir, `${input.id}.yaml`);

    const rendered = renderNode(input);
    const parsed = parseNode(rendered, filePath);

    assert.deepEqual(parsed.findings, []);
    assert.deepEqual(parsed.node, {
      ...input,
      file: filePath,
      malformed: false,
    });
  });

  it('round-trips numeric-looking string criterion ids as strings and keeps missing depends_on ids', () => {
    const input = makeNodeInput({
      depends_on: ['nonexistent-dependency'],
      acceptance_criteria: [
        { id: '1', criterion: 'First numeric string criterion.' },
        { id: '2', criterion: 'Second numeric string criterion.' },
      ],
    });
    const filePath = path.join(tempDir, `${input.id}.yaml`);

    assert.deepEqual(validateNodeInput(input), []);

    const parsed = parseNode(renderNode(input), filePath);

    assert.deepEqual(parsed.findings, []);
    assert.notEqual(parsed.node, null);
    if (parsed.node === null) {
      assert.fail('Expected parseNode to return a node');
    }

    assert.deepEqual(parsed.node, {
      ...input,
      file: filePath,
      malformed: false,
    });
    assert.equal(typeof parsed.node.acceptance_criteria[0]?.id, 'string');
    assert.equal(parsed.node.acceptance_criteria[0]?.id, '1');
    assert.equal(typeof parsed.node.acceptance_criteria[1]?.id, 'string');
    assert.equal(parsed.node.acceptance_criteria[1]?.id, '2');
    assert.deepEqual(parsed.node.depends_on, ['nonexistent-dependency']);
  });

  it('renderNode omits why when undefined, preserves key order, and ends with a newline', () => {
    const withoutWhy = makeNodeInput();
    const renderedWithoutWhy = renderNode(withoutWhy);

    assert.equal(renderedWithoutWhy.includes('why'), false);
    assert.equal(renderedWithoutWhy.endsWith('\n'), true);

    const parsedWithoutWhy = parse(renderedWithoutWhy) as {
      node: Record<string, unknown>;
    };
    assert.deepEqual(Object.keys(parsedWithoutWhy.node), [
      'id',
      'title',
      'depends_on',
      'scope',
      'acceptance_criteria',
      'milestones',
    ]);
    const criteriaWithoutWhy = parsedWithoutWhy.node.acceptance_criteria as Record<
      string,
      unknown
    >[];
    assert.deepEqual(Object.keys(criteriaWithoutWhy[0] ?? {}), ['id', 'criterion']);

    const withWhy = makeNodeInput({ why: 'Needed for auditing.' });
    const renderedWithWhy = renderNode(withWhy);

    assert.equal(renderedWithWhy.endsWith('\n'), true);
    const parsedWithWhy = parse(renderedWithWhy) as {
      node: Record<string, unknown>;
    };
    assert.deepEqual(Object.keys(parsedWithWhy.node), [
      'id',
      'title',
      'why',
      'depends_on',
      'scope',
      'acceptance_criteria',
      'milestones',
    ]);
  });

  it('renderNode does not validate invalid inputs', () => {
    const invalidInput = makeNodeInput({
      id: '../invalid',
      acceptance_criteria: [{ id: '', criterion: 'Empty id criterion.' }],
    });

    const rendered = renderNode(invalidInput);
    assert.equal(rendered.endsWith('\n'), true);
    const parsed = parse(rendered) as { node: { id: string } };
    assert.equal(parsed.node.id, '../invalid');
  });

  describe('invalid inputs produce problems and write nothing', () => {
    const invalidCases: Array<{ name: string; input: NodeInput }> = [
      { name: 'id "../x"', input: makeNodeInput({ id: '../x' }) },
      { name: 'id ".hidden"', input: makeNodeInput({ id: '.hidden' }) },
      { name: 'id ""', input: makeNodeInput({ id: '' }) },
      { name: 'id "a b"', input: makeNodeInput({ id: 'a b' }) },
      {
        name: 'criterion with empty id',
        input: makeNodeInput({
          acceptance_criteria: [
            { id: 'ac-1', criterion: 'Valid criterion.' },
            { id: '', criterion: 'Missing criterion id.' },
          ],
        }),
      },
    ];

    for (const testCase of invalidCases) {
      it(`rejects ${testCase.name} and writes nothing`, () => {
        const targetDir = path.join(tempDir, 'nodes');
        fs.mkdirSync(targetDir);

        const problems = validateNodeInput(testCase.input);
        assert.ok(problems.length >= 1, `Expected at least one problem for ${testCase.name}`);

        const result = writeNode(targetDir, testCase.input);
        assert.equal(result.ok, false);
        if (result.ok) {
          assert.fail(`Expected writeNode to fail for ${testCase.name}`);
        }
        assert.ok(result.problems.length >= 1);
        assert.deepEqual(fs.readdirSync(targetDir), []);
        assert.equal(fs.existsSync(path.join(tempDir, 'x.yaml')), false);
      });
    }
  });

  it('writes empty title, self dependency, repeated depends_on, and duplicate criterion ids as given', () => {
    const input = makeNodeInput({
      id: 'edge-node',
      title: '',
      depends_on: ['edge-node', 'dup-dep', 'dup-dep'],
      acceptance_criteria: [
        { id: 'same-id', criterion: 'First criterion.' },
        { id: 'same-id', criterion: 'Second criterion.' },
      ],
    });

    assert.deepEqual(validateNodeInput(input), []);

    const result = writeNode(tempDir, input);
    assert.equal(result.ok, true);
    if (!result.ok) {
      assert.fail('Expected writeNode to succeed');
    }

    const raw = fs.readFileSync(result.file, 'utf8');
    const parsed = parse(raw) as {
      node: {
        id: string;
        title: string;
        depends_on: string[];
        acceptance_criteria: Array<{ id: string; criterion: string }>;
      };
    };

    assert.equal(parsed.node.id, 'edge-node');
    assert.equal(parsed.node.title, '');
    assert.deepEqual(parsed.node.depends_on, ['edge-node', 'dup-dep', 'dup-dep']);
    assert.deepEqual(parsed.node.acceptance_criteria, [
      { id: 'same-id', criterion: 'First criterion.' },
      { id: 'same-id', criterion: 'Second criterion.' },
    ]);
  });

  it('fails without modifying existing file when target file already exists', () => {
    const input = makeNodeInput({ id: 'existing-node' });
    const existingFile = path.join(tempDir, 'existing-node.yaml');
    const originalContent = 'node:\n  id: existing-node\n  title: Original\n';
    fs.writeFileSync(existingFile, originalContent, 'utf8');

    const result = writeNode(tempDir, input);

    assert.equal(result.ok, false);
    if (result.ok) {
      assert.fail('Expected writeNode to fail when file already exists');
    }
    assert.equal(result.problems.length, 1);
    assert.equal(result.problems[0]?.endsWith('already exists'), true);
    assert.equal(fs.readFileSync(existingFile, 'utf8'), originalContent);
  });

  it('creates a missing directory when writing a node', () => {
    const missingDir = path.join(tempDir, 'nested', 'nodes');
    const input = makeNodeInput({ id: 'created-in-nested' });
    const expectedFile = path.join(missingDir, 'created-in-nested.yaml');

    assert.equal(fs.existsSync(missingDir), false);

    const result = writeNode(missingDir, input);

    assert.deepEqual(result, { ok: true, file: expectedFile });
    assert.equal(fs.existsSync(expectedFile), true);
    assert.equal(fs.readFileSync(expectedFile, 'utf8'), renderNode(input));
  });
});
```