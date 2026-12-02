=== FILE: src/journal.test.ts ===
```ts
import { afterEach, beforeEach, describe, it } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { appendEvent, readJournal, readReceipts } from './journal.ts';
import type {
  Activity,
  AttemptResult,
  AttemptStarted,
  Decision,
  JournalEvent,
  Receipt,
} from './types.ts';

function makeAttemptStarted(overrides: Partial<AttemptStarted> = {}): AttemptStarted {
  return {
    v: 1,
    type: 'attempt_started',
    at: '2026-12-02T08:00:00Z',
    node: 'a',
    attempt: 'a-1',
    executor: 'jules',
    ...overrides,
  };
}

function makeActivity(overrides: Partial<Activity> = {}): Activity {
  return {
    v: 1,
    type: 'activity',
    at: '2026-12-02T08:02:00Z',
    node: 'a',
    attempt: 'a-1',
    kind: 'write',
    pid: 4242,
    detail: 'writing module',
    ...overrides,
  };
}

function makeAttemptResult(overrides: Partial<AttemptResult> = {}): AttemptResult {
  return {
    v: 1,
    type: 'attempt_result',
    at: '2026-12-02T08:05:00Z',
    node: 'a',
    attempt: 'a-1',
    outcome: 'reached',
    commit: 'abc123',
    detail: 'implemented feature',
    ...overrides,
  };
}

function makeDecision(overrides: Partial<Decision> = {}): Decision {
  return {
    v: 1,
    type: 'decision',
    at: '2026-12-02T08:10:00Z',
    node: 'a',
    attempt: 'a-1',
    decision: 'accept',
    by: 'sab',
    note: 'verified',
    ...overrides,
  };
}

describe('readJournal', () => {
  let tmpDir: string;

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'gdad-'));
  });

  afterEach(() => {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  it('returns empty events and findings on a missing file', () => {
    const missingFile = path.join(tmpDir, 'does-not-exist.jsonl');

    const result = readJournal(missingFile);

    assert.deepEqual(result, { events: [], findings: [] });
  });

  it('parses valid lines, skips blank lines, and reports bad_record findings with 1-based line numbers', () => {
    const journalFile = path.join(tmpDir, 'journal.jsonl');
    const lines = [
      '{"v":1,"type":"attempt_started","at":"2026-12-02T08:00:00Z","node":"a","attempt":"a-1","executor":"jules"}',
      '',
      '{not valid json',
      '   \t  ',
      '{"v":1,"type":"attempt_result","at":"2026-12-02T08:05:00Z","node":"b","attempt":"b-1","outcome":"reached"}',
      '{"v":1,"type":"attempt_result","at":"2026-12-02T08:06:00Z","node":"a","attempt":"a-1","outcome":"reached","commit":"abc123"}',
    ];
    fs.writeFileSync(journalFile, `${lines.join('\n')}\n`, 'utf8');

    const { events, findings } = readJournal(journalFile);

    const expectedEvents: JournalEvent[] = [
      {
        v: 1,
        type: 'attempt_started',
        at: '2026-12-02T08:00:00Z',
        node: 'a',
        attempt: 'a-1',
        executor: 'jules',
      },
      {
        v: 1,
        type: 'attempt_result',
        at: '2026-12-02T08:06:00Z',
        node: 'a',
        attempt: 'a-1',
        outcome: 'reached',
        commit: 'abc123',
      },
    ];
    assert.deepEqual(events, expectedEvents);

    assert.equal(findings.length, 2);

    const nonJsonFinding = findings[0];
    assert.ok(nonJsonFinding);
    assert.equal(nonJsonFinding.kind, 'bad_record');
    assert.deepEqual(nonJsonFinding.nodes, []);
    assert.equal(nonJsonFinding.file, journalFile);
    assert.equal(nonJsonFinding.line, 3);
    assert.equal(nonJsonFinding.detail, 'line 3 is not JSON');

    const invalidEventFinding = findings[1];
    assert.ok(invalidEventFinding);
    assert.equal(invalidEventFinding.kind, 'bad_record');
    assert.deepEqual(invalidEventFinding.nodes, ['b']);
    assert.equal(invalidEventFinding.file, journalFile);
    assert.equal(invalidEventFinding.line, 5);
    assert.equal(typeof invalidEventFinding.detail, 'string');
    assert.ok(invalidEventFinding.detail.length > 0);
  });

  it('reports bad_record with empty nodes when an invalid JSON line has no non-empty node string', () => {
    const journalFile = path.join(tmpDir, 'journal.jsonl');
    const lines = [
      '{"v":1,"type":"attempt_started","at":"2026-12-02T08:00:00Z","node":"","attempt":"a-1","executor":"jules"}',
      '{"v":1,"type":"attempt_started","at":"2026-12-02T08:00:00Z","node":123,"attempt":"a-1","executor":"jules"}',
      'null',
    ];
    fs.writeFileSync(journalFile, `${lines.join('\n')}\n`, 'utf8');

    const { events, findings } = readJournal(journalFile);

    assert.deepEqual(events, []);
    assert.equal(findings.length, 3);

    for (let index = 0; index < findings.length; index += 1) {
      const finding = findings[index];
      assert.ok(finding);
      assert.equal(finding.kind, 'bad_record');
      assert.deepEqual(finding.nodes, []);
      assert.equal(finding.file, journalFile);
      assert.equal(finding.line, index + 1);
      assert.ok(finding.detail.length > 0);
    }
  });

  it('throws non-ENOENT errors when reading the journal', () => {
    assert.throws(() => readJournal(tmpDir), Error);
  });
});

describe('appendEvent', () => {
  let tmpDir: string;

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'gdad-'));
  });

  afterEach(() => {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  it('creates parent directories and the file, and readJournal returns the event deep-equal', () => {
    const journalFile = path.join(tmpDir, 'nested', 'state', 'journal.jsonl');
    const event = makeAttemptStarted({ base_commit: 'base001' });

    appendEvent(journalFile, event);

    assert.equal(fs.existsSync(journalFile), true);
    const { events, findings } = readJournal(journalFile);
    assert.deepEqual(findings, []);
    assert.deepEqual(events, [event]);
  });

  it('appends three events in order as exactly three newline-terminated lines', () => {
    const journalFile = path.join(tmpDir, 'journal.jsonl');
    const first = makeAttemptStarted();
    const second = makeActivity();
    const third = makeDecision();

    appendEvent(journalFile, first);
    appendEvent(journalFile, second);
    appendEvent(journalFile, third);

    const raw = fs.readFileSync(journalFile, 'utf8');
    assert.equal(raw.endsWith('\n'), true);
    const splitLines = raw.split('\n');
    assert.equal(splitLines.length, 4);
    assert.equal(splitLines[3], '');
    assert.ok(splitLines[0] && splitLines[0].length > 0);
    assert.ok(splitLines[1] && splitLines[1].length > 0);
    assert.ok(splitLines[2] && splitLines[2].length > 0);

    const { events, findings } = readJournal(journalFile);
    assert.deepEqual(findings, []);
    assert.deepEqual(events, [first, second, third]);
  });

  it('throws and writes nothing when appending an invalid event to a missing file', () => {
    const journalFile = path.join(tmpDir, 'absent', 'journal.jsonl');
    const invalidEvent: AttemptResult = {
      v: 1,
      type: 'attempt_result',
      at: '2026-12-02T08:05:00Z',
      node: 'a',
      attempt: 'a-1',
      outcome: 'reached',
    };

    assert.throws(
      () => appendEvent(journalFile, invalidEvent),
      (err: unknown) => {
        assert.ok(err instanceof Error);
        assert.ok(err.message.startsWith('invalid journal event: '));
        return true;
      },
    );

    assert.equal(fs.existsSync(journalFile), false);
  });

  it('throws and leaves an existing file unchanged when appending an invalid event', () => {
    const journalFile = path.join(tmpDir, 'journal.jsonl');
    const initial = makeAttemptStarted();
    appendEvent(journalFile, initial);
    const before = fs.readFileSync(journalFile, 'utf8');

    const invalidEvent: AttemptResult = {
      v: 1,
      type: 'attempt_result',
      at: '2026-12-02T08:05:00Z',
      node: 'a',
      attempt: 'a-1',
      outcome: 'reached',
    };

    assert.throws(
      () => appendEvent(journalFile, invalidEvent),
      (err: unknown) => {
        assert.ok(err instanceof Error);
        assert.ok(err.message.startsWith('invalid journal event: '));
        return true;
      },
    );

    const after = fs.readFileSync(journalFile, 'utf8');
    assert.equal(after, before);
  });

  it('separates a new event from a last line that has no trailing newline', () => {
    const journalFile = path.join(tmpDir, 'journal.jsonl');
    const firstLine =
      '{"v":1,"type":"attempt_started","at":"2026-12-02T08:00:00Z","node":"a","attempt":"a-1","executor":"jules"}';
    fs.writeFileSync(journalFile, firstLine, 'utf8');

    const second = makeAttemptResult();
    appendEvent(journalFile, second);

    const raw = fs.readFileSync(journalFile, 'utf8');
    assert.equal(raw.endsWith('\n'), true);
    const lines = raw.slice(0, -1).split('\n');
    assert.equal(lines.length, 2);
    assert.equal(lines[0], firstLine);

    const { events, findings } = readJournal(journalFile);
    assert.deepEqual(findings, []);
    assert.deepEqual(events, [
      {
        v: 1,
        type: 'attempt_started',
        at: '2026-12-02T08:00:00Z',
        node: 'a',
        attempt: 'a-1',
        executor: 'jules',
      },
      second,
    ]);
  });

  it('appends cleanly to an existing empty file without inserting a leading newline', () => {
    const journalFile = path.join(tmpDir, 'journal.jsonl');
    fs.writeFileSync(journalFile, '', 'utf8');

    const event = makeAttemptStarted();
    appendEvent(journalFile, event);

    const raw = fs.readFileSync(journalFile, 'utf8');
    assert.equal(raw.startsWith('\n'), false);
    assert.equal(raw.endsWith('\n'), true);
    assert.equal(raw.split('\n').length, 2);

    const { events, findings } = readJournal(journalFile);
    assert.deepEqual(findings, []);
    assert.deepEqual(events, [event]);
  });
});

describe('readReceipts', () => {
  let tmpDir: string;

  beforeEach(() => {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'gdad-'));
  });

  afterEach(() => {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  it('returns empty receipts and findings on a missing directory', () => {
    const missingDir = path.join(tmpDir, 'no-such-dir');

    const result = readReceipts(missingDir);

    assert.deepEqual(result, { receipts: [], findings: [] });
  });

  it('reads valid receipts, reports bad_record and unreadable findings, and ignores .txt files', () => {
    const receiptsDir = path.join(tmpDir, 'receipts');
    fs.mkdirSync(receiptsDir, { recursive: true });

    const validFile = path.join(receiptsDir, '01-valid.json');
    fs.writeFileSync(
      validFile,
      '{"v":1,"node":"a","attempt":"a-1","commit":"abc123","verdict":"pass","evaluator":"jev","at":"2026-12-02T09:00:00Z","findings":[]}',
      'utf8',
    );

    const invalidFile = path.join(receiptsDir, '02-invalid.json');
    fs.writeFileSync(
      invalidFile,
      '{"v":1,"node":"c","attempt":"c-1","commit":"def456","verdict":"unknown_verdict","evaluator":"jev","at":"2026-12-02T09:01:00Z","findings":[]}',
      'utf8',
    );

    const nonJsonFile = path.join(receiptsDir, '03-broken.json');
    fs.writeFileSync(nonJsonFile, '{not json at all', 'utf8');

    const ignoredFile = path.join(receiptsDir, '04-notes.txt');
    fs.writeFileSync(ignoredFile, 'ignored plain text file', 'utf8');

    const { receipts, findings } = readReceipts(receiptsDir);

    const expectedReceipt: Receipt = {
      v: 1,
      node: 'a',
      attempt: 'a-1',
      commit: 'abc123',
      verdict: 'pass',
      evaluator: 'jev',
      at: '2026-12-02T09:00:00Z',
      findings: [],
      file: validFile,
    };
    assert.deepEqual(receipts, [expectedReceipt]);

    assert.equal(findings.length, 2);

    const invalidFinding = findings[0];
    assert.ok(invalidFinding);
    assert.equal(invalidFinding.kind, 'bad_record');
    assert.deepEqual(invalidFinding.nodes, ['c']);
    assert.equal(invalidFinding.file, invalidFile);
    assert.ok(invalidFinding.detail.length > 0);

    const unreadableFinding = findings[1];
    assert.ok(unreadableFinding);
    assert.equal(unreadableFinding.kind, 'unreadable');
    assert.deepEqual(unreadableFinding.nodes, []);
    assert.equal(unreadableFinding.file, nonJsonFile);
    assert.ok(unreadableFinding.detail.length > 0);
  });

  it('reports bad_record with empty nodes when an invalid receipt has no non-empty node string', () => {
    const receiptsDir = path.join(tmpDir, 'receipts');
    fs.mkdirSync(receiptsDir, { recursive: true });

    const emptyNodeFile = path.join(receiptsDir, 'empty-node.json');
    fs.writeFileSync(
      emptyNodeFile,
      '{"v":1,"node":"","attempt":"d-1","commit":"def456","verdict":"pass","evaluator":"jev","at":"2026-12-02T09:00:00Z","findings":[]}',
      'utf8',
    );

    const { receipts, findings } = readReceipts(receiptsDir);

    assert.deepEqual(receipts, []);
    assert.equal(findings.length, 1);
    const finding = findings[0];
    assert.ok(finding);
    assert.equal(finding.kind, 'bad_record');
    assert.deepEqual(finding.nodes, []);
    assert.equal(finding.file, emptyNodeFile);
    assert.ok(finding.detail.length > 0);
  });

  it('returns receipts in ascending file-name order', () => {
    const receiptsDir = path.join(tmpDir, 'receipts');
    fs.mkdirSync(receiptsDir, { recursive: true });

    // Write out of order; JS default string order is: 10.json < 2.json < B.json < a.json
    const entries: Array<{ name: string; node: string; attempt: string }> = [
      { name: 'a.json', node: 'node-a', attempt: 'node-a-1' },
      { name: '2.json', node: 'node-2', attempt: 'node-2-1' },
      { name: 'B.json', node: 'node-B', attempt: 'node-B-1' },
      { name: '10.json', node: 'node-10', attempt: 'node-10-1' },
    ];

    for (const entry of entries) {
      const receiptJson = JSON.stringify({
        v: 1,
        node: entry.node,
        attempt: entry.attempt,
        commit: 'abc123',
        verdict: 'pass',
        evaluator: 'jev',
        at: '2026-12-02T09:00:00Z',
        findings: [],
      });
      fs.writeFileSync(path.join(receiptsDir, entry.name), receiptJson, 'utf8');
    }

    const { receipts, findings } = readReceipts(receiptsDir);

    assert.deepEqual(findings, []);
    assert.deepEqual(
      receipts.map((receipt) => path.basename(receipt.file)),
      ['10.json', '2.json', 'B.json', 'a.json'],
    );
    assert.deepEqual(
      receipts.map((receipt) => receipt.node),
      ['node-10', 'node-2', 'node-B', 'node-a'],
    );
  });

  it('throws non-ENOENT errors when reading the receipts directory', () => {
    const regularFile = path.join(tmpDir, 'not-a-directory');
    fs.writeFileSync(regularFile, 'hello', 'utf8');

    assert.throws(() => readReceipts(regularFile), Error);
  });
});
```