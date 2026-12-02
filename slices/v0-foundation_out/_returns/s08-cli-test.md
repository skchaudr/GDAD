=== FILE: src/cli.test.ts ===
```ts
import { after, afterEach, describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { main, type Deps } from './cli.ts';
import type { Receipt } from './types.ts';

const USAGE =
  'usage: gdad [-C <root>] [status | show <id> | new ... | start <id> ... | result <id> ... | activity <id> ... | accept|reject|defer|abandon <id> ...]';
const FIXED_NOW_INPUT = '2026-12-02T10:00:00Z';
const FIXED_NOW_ISO = new Date(FIXED_NOW_INPUT).toISOString();

type RunResult = {
  code: number;
  out: string[];
  err: string[];
};

type ReceiptFile = Omit<Receipt, 'file'>;

function runCli(argv: string[], root: string, overrides?: Partial<Deps>): RunResult {
  const out: string[] = [];
  const err: string[] = [];
  const deps: Deps = {
    cwd: root,
    now: () => new Date(FIXED_NOW_INPUT),
    user: 'tester',
    isAlive: () => true,
    ...overrides,
  };
  const code = main(
    argv,
    (line) => {
      out.push(line);
    },
    (line) => {
      err.push(line);
    },
    deps,
  );
  return { code, out, err };
}

function makeReceipt(overrides?: Partial<ReceiptFile>): ReceiptFile {
  return {
    v: 1,
    node: 'a',
    attempt: 'a-1',
    commit: 'abc',
    verdict: 'pass',
    evaluator: 'jev',
    at: FIXED_NOW_INPUT,
    findings: [],
    ...overrides,
  };
}

function nodeYaml(id: string, title: string, scope: string): string {
  return [
    'node:',
    `  id: ${id}`,
    `  title: ${title}`,
    '  depends_on: []',
    `  scope: ${scope}`,
    '  acceptance_criteria: []',
    '  milestones: []',
    '',
  ].join('\n');
}

describe('gdad CLI', () => {
  const tempDirs: string[] = [];

  function makeTempDir(): string {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'gdad-'));
    tempDirs.push(dir);
    return dir;
  }

  afterEach(() => {
    while (tempDirs.length > 0) {
      const dir = tempDirs.pop();
      if (dir !== undefined) {
        fs.rmSync(dir, { recursive: true, force: true });
      }
    }
  });

  it('1. empty project prints empty summary and exits 0', () => {
    const root = makeTempDir();
    fs.mkdirSync(path.join(root, 'nodes'));

    const res = runCli(['status'], root);
    assert.equal(res.code, 0);
    assert.deepEqual(res.err, []);
    assert.deepEqual(res.out, [
      'Nodes: 0',
      'Depth:',
      '  (none)',
      'Eligible now: (none)',
      'Findings: 0',
    ]);
  });

  it('no command behaves identically to status', () => {
    const root = makeTempDir();
    fs.mkdirSync(path.join(root, 'nodes'));

    const noArg = runCli([], root);
    const status = runCli(['status'], root);
    assert.equal(noArg.code, 0);
    assert.deepEqual(noArg.err, []);
    assert.deepEqual(noArg.out, status.out);
  });

  it('2. missing nodes directory exits 2 with cannot read error', () => {
    const root = makeTempDir();

    const res = runCli(['status'], root);
    assert.equal(res.code, 2);
    assert.deepEqual(res.out, []);
    assert.equal(res.err.length, 1);
    assert.ok(res.err[0]?.startsWith('gdad: cannot read '));
  });

  it('3. new creates nodes directory and nodes, then status renders graph and frontier', () => {
    const root = makeTempDir();
    const expectedA = path.join(root, 'nodes', 'a.yaml');
    const expectedB = path.join(root, 'nodes', 'b.yaml');

    const resA = runCli(
      ['new', '--id', 'a', '--title', 'Build a', '--scope', 'Scope a'],
      root,
    );
    assert.equal(resA.code, 0);
    assert.deepEqual(resA.err, []);
    assert.deepEqual(resA.out, [`created ${expectedA}`]);
    assert.ok(fs.existsSync(expectedA));

    const resB = runCli(
      ['new', '--id', 'b', '--title', 'Build b', '--scope', 'Scope b', '--depends-on', 'a'],
      root,
    );
    assert.equal(resB.code, 0);
    assert.deepEqual(resB.err, []);
    assert.deepEqual(resB.out, [`created ${expectedB}`]);
    assert.ok(fs.existsSync(expectedB));

    const status = runCli(['status'], root);
    assert.equal(status.code, 0);
    assert.deepEqual(status.err, []);
    assert.deepEqual(status.out, [
      'Nodes: 2',
      '  a  not_started  Build a',
      '  b  not_started  Build b  [depends on: a]',
      'Depth:',
      '  1: a',
      '  2: b',
      'Eligible now: a',
      'Findings: 0',
    ]);
  });

  it('new records why, criteria with 1-based ids, and milestones', () => {
    const root = makeTempDir();

    const created = runCli(
      [
        'new',
        '--id',
        'a',
        '--title',
        'Build a',
        '--scope',
        'Scope a',
        '--why',
        'Needed first',
        '--criterion',
        'Passes checks',
        '--criterion',
        'Clean output',
        '--milestone',
        'M1',
      ],
      root,
    );
    assert.equal(created.code, 0);
    assert.deepEqual(created.err, []);

    const detail = runCli(['show', 'a'], root);
    assert.equal(detail.code, 0);
    assert.deepEqual(detail.err, []);
    assert.ok(detail.out.includes('Why: Needed first'));
    assert.ok(detail.out.includes('Acceptance criteria:'));
    assert.ok(detail.out.includes('  1  Passes checks'));
    assert.ok(detail.out.includes('  2  Clean output'));
    assert.ok(detail.out.includes('Milestones:'));
    assert.ok(detail.out.includes('  - M1'));
  });

  it('4. new with an existing id exits 2 and reports the existing file', () => {
    const root = makeTempDir();
    const existingPath = path.join(root, 'nodes', 'a.yaml');

    const first = runCli(
      ['new', '--id', 'a', '--title', 'Build a', '--scope', 'Scope a'],
      root,
    );
    assert.equal(first.code, 0);

    const dup = runCli(
      ['new', '--id', 'a', '--title', 'Another a', '--scope', 'Other scope'],
      root,
    );
    assert.equal(dup.code, 2);
    assert.deepEqual(dup.out, []);
    assert.deepEqual(dup.err, [`gdad: node a already exists (${existingPath})`]);
  });

  it('5. new without --title exits 2 with usage line', () => {
    const root = makeTempDir();

    const res = runCli(['new', '--id', 'a', '--scope', 'Scope a'], root);
    assert.equal(res.code, 2);
    assert.deepEqual(res.out, []);
    assert.deepEqual(res.err, [USAGE]);
  });

  it('6. new with missing dependency exits 0 and prints missing_dependency finding', () => {
    const root = makeTempDir();
    const expectedC = path.join(root, 'nodes', 'c.yaml');

    const res = runCli(
      ['new', '--id', 'c', '--title', 'Build c', '--scope', 'Scope c', '--depends-on', 'zz'],
      root,
    );
    assert.equal(res.code, 0);
    assert.deepEqual(res.err, []);
    assert.equal(res.out[0], `created ${expectedC}`);
    assert.equal(res.out[1], 'Findings: 1');
    assert.ok(res.out.some((line) => line.startsWith('  ! missing_dependency [c, zz] ')));
  });

  it('12. record edge cases: missing attempt, defer without attempt, orphan, duplicate start, unknown node', () => {
    const root = makeTempDir();
    assert.equal(
      runCli(['new', '--id', 'a', '--title', 'Build a', '--scope', 'Scope a'], root).code,
      0,
    );
    assert.equal(
      runCli(['new', '--id', 'b', '--title', 'Build b', '--scope', 'Scope b'], root).code,
      0,
    );

    const noAttemptResult = runCli(['result', 'b', '--outcome', 'blocked'], root);
    assert.equal(noAttemptResult.code, 2);
    assert.deepEqual(noAttemptResult.out, []);
    assert.deepEqual(noAttemptResult.err, ['gdad: b has no attempt']);

    const noAttemptActivity = runCli(['activity', 'b', '--kind', 'read'], root);
    assert.equal(noAttemptActivity.code, 2);
    assert.deepEqual(noAttemptActivity.out, []);
    assert.deepEqual(noAttemptActivity.err, ['gdad: b has no attempt']);

    const deferB = runCli(['defer', 'b', '--note', 'later'], root);
    assert.equal(deferB.code, 0);
    assert.deepEqual(deferB.err, []);
    assert.deepEqual(deferB.out, ['recorded decision on b']);

    const showB = runCli(['show', 'b'], root);
    assert.equal(showB.code, 0);
    assert.ok(showB.out.includes('Status: deferred'));
    assert.ok(showB.out.includes(`Decision: defer by tester at ${FIXED_NOW_ISO}`));
    assert.ok(showB.out.includes('  Note: later'));

    const startA = runCli(['start', 'a', '--executor', 'jules'], root);
    assert.equal(startA.code, 0);
    assert.deepEqual(startA.out, ['started a-1 on a']);

    const orphanResult = runCli(
      ['result', 'a', '--attempt', 'zz', '--outcome', 'blocked'],
      root,
    );
    assert.equal(orphanResult.code, 0);
    assert.deepEqual(orphanResult.err, []);
    assert.equal(orphanResult.out[0], 'recorded attempt_result for zz on a');
    assert.ok(orphanResult.out.some((line) => line.startsWith('  ! orphan_record [a] ')));

    const dupStart = runCli(['start', 'a', '--executor', 'jules', '--attempt', 'a-1'], root);
    assert.equal(dupStart.code, 0);
    assert.deepEqual(dupStart.err, []);
    assert.equal(dupStart.out[0], 'started a-1 on a');
    assert.ok(dupStart.out.some((line) => line.startsWith('  ! bad_record [a] ')));

    const startUnknown = runCli(['start', 'zz', '--executor', 'jules'], root);
    assert.equal(startUnknown.code, 0);
    assert.deepEqual(startUnknown.err, []);
    assert.deepEqual(startUnknown.out, ['started zz-1 on zz']);

    const status = runCli(['status'], root);
    assert.equal(status.code, 0);
    assert.ok(status.out.some((line) => line.startsWith('  ! unknown_node [zz] ')));
  });

  it('activity records latest activity and appears in show', () => {
    const root = makeTempDir();
    assert.equal(
      runCli(['new', '--id', 'a', '--title', 'Build a', '--scope', 'Scope a'], root).code,
      0,
    );
    assert.equal(runCli(['start', 'a', '--executor', 'jules'], root).code, 0);

    const act = runCli(
      ['activity', 'a', '--kind', 'write', '--pid', '1234', '--detail', 'editing file'],
      root,
    );
    assert.equal(act.code, 0);
    assert.deepEqual(act.err, []);
    assert.deepEqual(act.out, ['recorded activity for a-1 on a']);

    const detail = runCli(['show', 'a'], root);
    assert.equal(detail.code, 0);
    assert.ok(detail.out.includes(`Last activity: write at ${FIXED_NOW_ISO}: editing file`));
  });

  it('13. result --outcome reached without --commit exits 2 with invalid journal event error', () => {
    const root = makeTempDir();
    assert.equal(
      runCli(['new', '--id', 'a', '--title', 'Build a', '--scope', 'Scope a'], root).code,
      0,
    );
    assert.equal(runCli(['start', 'a', '--executor', 'jules'], root).code, 0);

    const res = runCli(['result', 'a', '--outcome', 'reached'], root);
    assert.equal(res.code, 2);
    assert.deepEqual(res.out, []);
    assert.equal(res.err.length, 1);
    assert.ok(res.err[0]?.startsWith('gdad: invalid journal event: '));
  });

  it('14. show unknown id exits 2 and unknown command or flag exits 2 with usage', () => {
    const root = makeTempDir();
    assert.equal(
      runCli(['new', '--id', 'a', '--title', 'Build a', '--scope', 'Scope a'], root).code,
      0,
    );

    const showMissing = runCli(['show', 'zz'], root);
    assert.equal(showMissing.code, 2);
    assert.deepEqual(showMissing.out, []);
    assert.deepEqual(showMissing.err, ['gdad: no node with id zz']);

    const unknownCmd = runCli(['frobnicate'], root);
    assert.equal(unknownCmd.code, 2);
    assert.deepEqual(unknownCmd.out, []);
    assert.deepEqual(unknownCmd.err, [USAGE]);

    const unknownFlag = runCli(['status', '--bogus'], root);
    assert.equal(unknownFlag.code, 2);
    assert.deepEqual(unknownFlag.out, []);
    assert.deepEqual(unknownFlag.err, [USAGE]);
  });

  it('15. duplicate node ids stop status with exit 1 but do not block record commands', () => {
    const root = makeTempDir();
    assert.equal(
      runCli(['new', '--id', 'a', '--title', 'Build a', '--scope', 'Scope a'], root).code,
      0,
    );
    fs.writeFileSync(
      path.join(root, 'nodes', 'y1.yaml'),
      nodeYaml('y', 'First y', 'Scope y1'),
      'utf8',
    );
    fs.writeFileSync(
      path.join(root, 'nodes', 'y2.yaml'),
      nodeYaml('y', 'Second y', 'Scope y2'),
      'utf8',
    );

    const status = runCli(['status'], root);
    assert.equal(status.code, 1);
    assert.deepEqual(status.err, ['gdad: duplicate node ids; graph not built']);
    assert.ok(status.out.some((line) => line.startsWith('  ! duplicate_id [y] ')));

    const startA = runCli(['start', 'a', '--executor', 'jules'], root);
    assert.equal(startA.code, 0);
    assert.deepEqual(startA.err, []);
    assert.deepEqual(startA.out, ['started a-1 on a']);

    const journalPath = path.join(root, '.gdad', 'journal.jsonl');
    const journalLines = fs
      .readFileSync(journalPath, 'utf8')
      .trim()
      .split('\n');
    assert.equal(journalLines.length, 1);
  });

  it('16. -C <root> reads the target project from a different cwd', () => {
    const projectRoot = makeTempDir();
    const otherCwd = makeTempDir();

    assert.equal(
      runCli(['new', '--id', 'a', '--title', 'Build a', '--scope', 'Scope a'], projectRoot)
        .code,
      0,
    );

    const absoluteRes = runCli(['-C', projectRoot, 'status'], otherCwd);
    assert.equal(absoluteRes.code, 0);
    assert.deepEqual(absoluteRes.err, []);
    assert.ok(absoluteRes.out.includes('Nodes: 1'));
    assert.ok(absoluteRes.out.includes('  a  not_started  Build a'));

    const relativeRoot = path.relative(otherCwd, projectRoot);
    const relativeRes = runCli(['-C', relativeRoot, 'status'], otherCwd);
    assert.equal(relativeRes.code, 0);
    assert.deepEqual(relativeRes.err, []);
    assert.deepEqual(relativeRes.out, absoluteRes.out);
  });

  it('17. bad journal line appears as bad_record finding in status with exit 0', () => {
    const root = makeTempDir();
    assert.equal(
      runCli(['new', '--id', 'a', '--title', 'Build a', '--scope', 'Scope a'], root).code,
      0,
    );
    fs.mkdirSync(path.join(root, '.gdad'), { recursive: true });
    fs.writeFileSync(path.join(root, '.gdad', 'journal.jsonl'), 'not valid json\n', 'utf8');

    const status = runCli(['status'], root);
    assert.equal(status.code, 0);
    assert.deepEqual(status.err, []);
    assert.ok(status.out.some((line) => line.startsWith('  ! bad_record [] ')));
  });

  it('18. deferring or abandoning an eligible node removes it from Eligible now', () => {
    const root = makeTempDir();
    assert.equal(
      runCli(['new', '--id', 'a', '--title', 'Build a', '--scope', 'Scope a'], root).code,
      0,
    );

    const before = runCli(['status'], root);
    assert.equal(before.code, 0);
    assert.ok(before.out.includes('Eligible now: a'));

    const deferred = runCli(['defer', 'a'], root);
    assert.equal(deferred.code, 0);
    assert.deepEqual(deferred.out, ['recorded decision on a']);

    const afterDefer = runCli(['status'], root);
    assert.equal(afterDefer.code, 0);
    assert.ok(afterDefer.out.includes('Eligible now: (none)'));

    const abandoned = runCli(['abandon', 'a'], root);
    assert.equal(abandoned.code, 0);
    assert.deepEqual(abandoned.out, ['recorded decision on a']);

    const afterAbandon = runCli(['status'], root);
    assert.equal(afterAbandon.code, 0);
    assert.ok(afterAbandon.out.includes('Eligible now: (none)'));
  });

  it('18 (entry point). spawning src/cli.ts directly prints the same summary and exits 0', () => {
    const root = makeTempDir();
    assert.equal(
      runCli(['new', '--id', 'a', '--title', 'Build a', '--scope', 'Scope a'], root).code,
      0,
    );

    const expected = runCli(['status'], root);
    assert.equal(expected.code, 0);

    const cliPath = fileURLToPath(new URL('./cli.ts', import.meta.url));
    const repoRoot = path.dirname(path.dirname(cliPath));
    const spawned = spawnSync(
      process.execPath,
      ['--import', 'tsx', cliPath, '-C', root, 'status'],
      { cwd: repoRoot, encoding: 'utf8' },
    );

    assert.equal(spawned.status, 0);
    assert.equal(spawned.stderr, '');
    assert.equal(spawned.stdout, `${expected.out.join('\n')}\n`);
  });

  it('19. spawning src/cli.ts through a symlink prints the same summary and exits 0', () => {
    const root = makeTempDir();
    const tmp = makeTempDir();
    assert.equal(
      runCli(['new', '--id', 'a', '--title', 'Build a', '--scope', 'Scope a'], root).code,
      0,
    );

    const expected = runCli(['status'], root);
    assert.equal(expected.code, 0);

    const cliPath = fileURLToPath(new URL('./cli.ts', import.meta.url));
    const repoRoot = path.dirname(path.dirname(cliPath));
    const linkPath = path.join(tmp, 'gdad.ts');
    fs.symlinkSync(cliPath, linkPath);

    const spawned = spawnSync(
      process.execPath,
      ['--import', 'tsx', linkPath, '-C', root, 'status'],
      { cwd: repoRoot, encoding: 'utf8' },
    );

    assert.equal(spawned.status, 0);
    assert.equal(spawned.stderr, '');
    assert.equal(spawned.stdout, `${expected.out.join('\n')}\n`);
  });
});

describe('gdad CLI lifecycle story (cases 7-11)', () => {
  const storyRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'gdad-'));

  const createA = runCli(
    ['new', '--id', 'a', '--title', 'Build a', '--scope', 'Scope a'],
    storyRoot,
  );
  assert.equal(createA.code, 0);

  const createB = runCli(
    ['new', '--id', 'b', '--title', 'Build b', '--scope', 'Scope b', '--depends-on', 'a'],
    storyRoot,
  );
  assert.equal(createB.code, 0);

  after(() => {
    fs.rmSync(storyRoot, { recursive: true, force: true });
  });

  it('7. start a records first attempt, updates status with Active section, and shows attempt in detail', () => {
    const started = runCli(['start', 'a', '--executor', 'jules'], storyRoot);
    assert.equal(started.code, 0);
    assert.deepEqual(started.err, []);
    assert.deepEqual(started.out, ['started a-1 on a']);

    const journalPath = path.join(storyRoot, '.gdad', 'journal.jsonl');
    const journalLines = fs
      .readFileSync(journalPath, 'utf8')
      .trim()
      .split('\n');
    assert.equal(journalLines.length, 1);

    const status = runCli(['status'], storyRoot);
    assert.equal(status.code, 0);
    assert.deepEqual(status.err, []);
    assert.ok(status.out.includes('  a  running  Build a'));
    assert.ok(status.out.includes('Active:'));
    assert.ok(status.out.some((line) => line.startsWith('  a  a-1  jules  ')));

    const detail = runCli(['show', 'a'], storyRoot);
    assert.equal(detail.code, 0);
    assert.deepEqual(detail.err, []);
    assert.ok(detail.out.includes('Attempt: a-1 (1 total), executor jules'));
  });

  it('8. result a reached moves status to awaiting_evaluation', () => {
    const res = runCli(
      ['result', 'a', '--outcome', 'reached', '--commit', 'abc'],
      storyRoot,
    );
    assert.equal(res.code, 0);
    assert.deepEqual(res.err, []);
    assert.deepEqual(res.out, ['recorded attempt_result for a-1 on a']);

    const status = runCli(['status'], storyRoot);
    assert.equal(status.code, 0);
    assert.deepEqual(status.err, []);
    assert.ok(status.out.includes('  a  awaiting_evaluation  Build a'));
  });

  it('9. passing receipt makes a evaluated_pass and unlocks b as eligible', () => {
    const receiptsDir = path.join(storyRoot, '.gdad', 'receipts');
    fs.mkdirSync(receiptsDir, { recursive: true });
    fs.writeFileSync(
      path.join(receiptsDir, 'r1.json'),
      JSON.stringify(makeReceipt()),
      'utf8',
    );

    const status = runCli(['status'], storyRoot);
    assert.equal(status.code, 0);
    assert.deepEqual(status.err, []);
    assert.ok(status.out.includes('  a  evaluated_pass  Build a'));
    assert.ok(status.out.includes('Eligible now: b'));
  });

  it('10. reject a blocks b eligibility; accept a records human decision in show', () => {
    const rejected = runCli(['reject', 'a'], storyRoot);
    assert.equal(rejected.code, 0);
    assert.deepEqual(rejected.err, []);
    assert.deepEqual(rejected.out, ['recorded decision for a-1 on a']);

    const afterReject = runCli(['status'], storyRoot);
    assert.equal(afterReject.code, 0);
    assert.ok(afterReject.out.includes('  a  rejected  Build a'));
    const eligibleLine = afterReject.out.find((line) => line.startsWith('Eligible now: '));
    assert.ok(eligibleLine !== undefined);
    const eligibleIds = eligibleLine
      .slice('Eligible now: '.length)
      .split(', ')
      .filter((item) => item !== '(none)');
    assert.ok(!eligibleIds.includes('b'));

    const accepted = runCli(['accept', 'a'], storyRoot, { user: 'sab' });
    assert.equal(accepted.code, 0);
    assert.deepEqual(accepted.err, []);
    assert.deepEqual(accepted.out, ['recorded decision for a-1 on a']);

    const detail = runCli(['show', 'a'], storyRoot);
    assert.equal(detail.code, 0);
    assert.deepEqual(detail.err, []);
    assert.ok(detail.out.includes(`Decision: accept by sab at ${FIXED_NOW_ISO}`));
  });

  it('11. start a again begins a-2 and status follows the new running attempt', () => {
    const started = runCli(['start', 'a', '--executor', 'jules'], storyRoot);
    assert.equal(started.code, 0);
    assert.deepEqual(started.err, []);
    assert.deepEqual(started.out, ['started a-2 on a']);

    const status = runCli(['status'], storyRoot);
    assert.equal(status.code, 0);
    assert.deepEqual(status.err, []);
    assert.ok(status.out.includes('  a  running  Build a'));

    const detail = runCli(['show', 'a'], storyRoot);
    assert.equal(detail.code, 0);
    assert.ok(detail.out.includes('Attempt: a-2 (2 total), executor jules'));
  });
});
```