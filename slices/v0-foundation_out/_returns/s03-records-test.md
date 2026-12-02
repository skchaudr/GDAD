=== FILE: src/records.test.ts ===
```ts
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { isTimestamp, parseEvent, parseReceipt, serializeEvent } from './records.ts';
import type {
  Activity,
  AttemptResult,
  AttemptStarted,
  Decision,
  JournalEvent,
  Receipt,
} from './types.ts';

const VALID_TIMESTAMP = '2026-12-02T08:15:00Z';
const VALID_TIMESTAMP_MS = '2026-12-02T08:15:00.123Z';

function makeAttemptStarted(overrides: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    v: 1,
    type: 'attempt_started',
    at: VALID_TIMESTAMP,
    node: 'node-1',
    attempt: 'attempt-1',
    executor: 'codex',
    ...overrides,
  };
}

function makeAttemptResult(overrides: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    v: 1,
    type: 'attempt_result',
    at: VALID_TIMESTAMP,
    node: 'node-1',
    attempt: 'attempt-1',
    outcome: 'reached',
    commit: 'abc1234',
    ...overrides,
  };
}

function makeActivity(overrides: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    v: 1,
    type: 'activity',
    at: VALID_TIMESTAMP,
    node: 'node-1',
    attempt: 'attempt-1',
    kind: 'write',
    ...overrides,
  };
}

function makeDecision(overrides: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    v: 1,
    type: 'decision',
    at: VALID_TIMESTAMP,
    node: 'node-1',
    attempt: 'attempt-1',
    decision: 'accept',
    by: 'sab',
    ...overrides,
  };
}

function makeReceiptInput(overrides: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    v: 1,
    node: 'node-1',
    attempt: 'attempt-1',
    commit: 'abc1234',
    verdict: 'pass',
    evaluator: 'eval-1',
    at: VALID_TIMESTAMP,
    findings: [],
    ...overrides,
  };
}

describe('isTimestamp', () => {
  it('accepts valid ISO 8601 UTC timestamps with and without milliseconds', () => {
    assert.equal(isTimestamp(VALID_TIMESTAMP), true);
    assert.equal(isTimestamp(VALID_TIMESTAMP_MS), true);
    assert.equal(isTimestamp('2026-12-02T08:15:00.1Z'), true);
    assert.equal(isTimestamp('2026-12-02T08:15:00.12Z'), true);
  });

  it('rejects non-UTC, malformed, out-of-range, and non-string values', () => {
    assert.equal(isTimestamp('2026-12-02 08:15:00'), false);
    assert.equal(isTimestamp('2026-12-02T08:15:00+01:00'), false);
    assert.equal(isTimestamp('2026-13-40T99:99:99Z'), false);
    assert.equal(isTimestamp('2026-12-02T08:15:00.1234Z'), false);
    assert.equal(isTimestamp('2026-12-02T08:15:00.Z'), false);
    assert.equal(isTimestamp(1733127300000), false);
    assert.equal(isTimestamp(null), false);
    assert.equal(isTimestamp(undefined), false);
    assert.equal(isTimestamp({}), false);
  });
});

describe('parseEvent', () => {
  it('parses one valid event of each type with optional keys absent and present', () => {
    const cases: Array<{
      label: string;
      input: Record<string, unknown>;
      expected: JournalEvent;
      expectedKeys: string[];
    }> = [
      {
        label: 'attempt_started without optional keys',
        input: makeAttemptStarted(),
        expected: {
          v: 1,
          type: 'attempt_started',
          at: VALID_TIMESTAMP,
          node: 'node-1',
          attempt: 'attempt-1',
          executor: 'codex',
        },
        expectedKeys: ['v', 'type', 'at', 'node', 'attempt', 'executor'],
      },
      {
        label: 'attempt_started with base_commit',
        input: makeAttemptStarted({ base_commit: 'base000' }),
        expected: {
          v: 1,
          type: 'attempt_started',
          at: VALID_TIMESTAMP,
          node: 'node-1',
          attempt: 'attempt-1',
          executor: 'codex',
          base_commit: 'base000',
        },
        expectedKeys: ['v', 'type', 'at', 'node', 'attempt', 'executor', 'base_commit'],
      },
      {
        label: 'attempt_result reached without detail',
        input: makeAttemptResult(),
        expected: {
          v: 1,
          type: 'attempt_result',
          at: VALID_TIMESTAMP,
          node: 'node-1',
          attempt: 'attempt-1',
          outcome: 'reached',
          commit: 'abc1234',
        },
        expectedKeys: ['v', 'type', 'at', 'node', 'attempt', 'outcome', 'commit'],
      },
      {
        label: 'attempt_result reached with detail',
        input: makeAttemptResult({ detail: 'all checks passed' }),
        expected: {
          v: 1,
          type: 'attempt_result',
          at: VALID_TIMESTAMP,
          node: 'node-1',
          attempt: 'attempt-1',
          outcome: 'reached',
          commit: 'abc1234',
          detail: 'all checks passed',
        },
        expectedKeys: ['v', 'type', 'at', 'node', 'attempt', 'outcome', 'commit', 'detail'],
      },
      {
        label: 'activity without optional keys',
        input: makeActivity({ kind: 'read' }),
        expected: {
          v: 1,
          type: 'activity',
          at: VALID_TIMESTAMP,
          node: 'node-1',
          attempt: 'attempt-1',
          kind: 'read',
        },
        expectedKeys: ['v', 'type', 'at', 'node', 'attempt', 'kind'],
      },
      {
        label: 'activity with pid and detail',
        input: makeActivity({ kind: 'other', pid: 4321, detail: 'waiting on build' }),
        expected: {
          v: 1,
          type: 'activity',
          at: VALID_TIMESTAMP,
          node: 'node-1',
          attempt: 'attempt-1',
          kind: 'other',
          pid: 4321,
          detail: 'waiting on build',
        },
        expectedKeys: ['v', 'type', 'at', 'node', 'attempt', 'kind', 'pid', 'detail'],
      },
      {
        label: 'decision with attempt and without note',
        input: makeDecision({ decision: 'reject' }),
        expected: {
          v: 1,
          type: 'decision',
          at: VALID_TIMESTAMP,
          node: 'node-1',
          attempt: 'attempt-1',
          decision: 'reject',
          by: 'sab',
        },
        expectedKeys: ['v', 'type', 'at', 'node', 'attempt', 'decision', 'by'],
      },
      {
        label: 'decision with attempt and note',
        input: makeDecision({ decision: 'abandon', note: 'superseded by new design' }),
        expected: {
          v: 1,
          type: 'decision',
          at: VALID_TIMESTAMP,
          node: 'node-1',
          attempt: 'attempt-1',
          decision: 'abandon',
          by: 'sab',
          note: 'superseded by new design',
        },
        expectedKeys: ['v', 'type', 'at', 'node', 'attempt', 'decision', 'by', 'note'],
      },
    ];

    for (const testCase of cases) {
      const parsed = parseEvent(testCase.input);
      assert.equal(parsed.ok, true, testCase.label);
      assert.notEqual(parsed.event, testCase.input, `${testCase.label}: should return a new object`);
      assert.deepEqual(parsed.event, testCase.expected, testCase.label);
      assert.deepEqual(
        Object.keys(parsed.event).sort(),
        [...testCase.expectedKeys].sort(),
        `${testCase.label}: keys should match contract`,
      );
    }
  });

  it('rejects non-plain-object values', () => {
    for (const invalid of [null, undefined, [], 'event', 42, true]) {
      const parsed = parseEvent(invalid);
      assert.equal(parsed.ok, false);
      assert.ok(parsed.problems.length >= 1);
    }
  });

  it('rejects v of 2, v of "1", and missing type', () => {
    const versionTwo = parseEvent(makeAttemptStarted({ v: 2 }));
    assert.equal(versionTwo.ok, false);
    assert.equal(versionTwo.problems.length, 1);
    assert.ok(versionTwo.problems[0]?.includes('v'));

    const versionString = parseEvent(makeAttemptStarted({ v: '1' }));
    assert.equal(versionString.ok, false);
    assert.equal(versionString.problems.length, 1);
    assert.ok(versionString.problems[0]?.includes('v'));

    const withoutType = makeAttemptStarted();
    delete withoutType.type;
    const missingType = parseEvent(withoutType);
    assert.equal(missingType.ok, false);
    assert.ok(missingType.problems.some((problem) => problem.includes('type')));
  });

  it('skips type-specific and unknown-key checks when type is missing or invalid', () => {
    const invalidType = parseEvent({
      v: 1,
      type: 'not_a_type',
      at: VALID_TIMESTAMP,
      node: 'node-1',
      attempt: 'attempt-1',
      unexpected_extra: 'ignored',
    });
    assert.equal(invalidType.ok, false);
    assert.equal(invalidType.problems.length, 1);
    assert.ok(invalidType.problems[0]?.includes('type'));
  });

  it('requires commit when attempt_result outcome is reached, and allows omitting commit when blocked', () => {
    const reachedWithoutCommit = makeAttemptResult();
    delete reachedWithoutCommit.commit;
    const reachedParsed = parseEvent(reachedWithoutCommit);
    assert.equal(reachedParsed.ok, false);
    assert.equal(reachedParsed.problems.length, 1);
    assert.ok(reachedParsed.problems[0]?.includes('commit'));

    const blockedWithoutCommit = makeAttemptResult({ outcome: 'blocked' });
    delete blockedWithoutCommit.commit;
    const blockedParsed = parseEvent(blockedWithoutCommit);
    assert.equal(blockedParsed.ok, true);
    assert.deepEqual(blockedParsed.event, {
      v: 1,
      type: 'attempt_result',
      at: VALID_TIMESTAMP,
      node: 'node-1',
      attempt: 'attempt-1',
      outcome: 'blocked',
    });
    assert.equal(Object.hasOwn(blockedParsed.event, 'commit'), false);
  });

  it('rejects invalid activity pid values and null optional detail', () => {
    for (const badPid of [0, -1, 1.5, '123']) {
      const parsed = parseEvent(makeActivity({ pid: badPid }));
      assert.equal(parsed.ok, false, `expected pid ${String(badPid)} to fail`);
      assert.equal(parsed.problems.length, 1);
      assert.ok(parsed.problems[0]?.includes('pid'));
    }

    const nullDetail = parseEvent(makeActivity({ detail: null }));
    assert.equal(nullDetail.ok, false);
    assert.equal(nullDetail.problems.length, 1);
    assert.ok(nullDetail.problems[0]?.includes('detail'));
  });

  it('reports an unknown key on an otherwise valid event', () => {
    const parsed = parseEvent(makeAttemptStarted({ mystery_field: 'unexpected' }));
    assert.equal(parsed.ok, false);
    assert.equal(parsed.problems.length, 1);
    assert.ok(parsed.problems[0]?.includes('mystery_field'));
  });

  it('reports every problem on one event in contract key order', () => {
    const parsed = parseEvent({
      extra_first: true,
      base_commit: '',
      executor: 99,
      attempt: '',
      node: '',
      at: '2026-12-02 08:15:00',
      type: 'attempt_started',
      v: 2,
      extra_second: 'value',
    });

    assert.equal(parsed.ok, false);
    const expectedKeyOrder = [
      'v',
      'at',
      'node',
      'attempt',
      'executor',
      'base_commit',
      'extra_first',
      'extra_second',
    ];
    assert.equal(parsed.problems.length, expectedKeyOrder.length);
    for (let index = 0; index < expectedKeyOrder.length; index += 1) {
      const expectedKey = expectedKeyOrder[index];
      const problem = parsed.problems[index];
      assert.ok(expectedKey !== undefined);
      assert.ok(
        problem?.includes(expectedKey),
        `problem[${index}] (${String(problem)}) should name "${expectedKey}"`,
      );
    }
  });

  it('allows decision without attempt, and rejects missing attempt on other event types', () => {
    const decisionInput = makeDecision({ decision: 'defer' });
    delete decisionInput.attempt;
    const parsedDecision = parseEvent(decisionInput);
    assert.equal(parsedDecision.ok, true);
    assert.deepEqual(parsedDecision.event, {
      v: 1,
      type: 'decision',
      at: VALID_TIMESTAMP,
      node: 'node-1',
      decision: 'defer',
      by: 'sab',
    });
    assert.equal(Object.hasOwn(parsedDecision.event, 'attempt'), false);
    assert.equal(
      serializeEvent(parsedDecision.event),
      '{"v":1,"type":"decision","at":"2026-12-02T08:15:00Z","node":"node-1","decision":"defer","by":"sab"}',
    );

    const missingAttemptInputs: Array<{ label: string; input: Record<string, unknown> }> = [
      { label: 'attempt_started', input: makeAttemptStarted() },
      { label: 'attempt_result', input: makeAttemptResult() },
      { label: 'activity', input: makeActivity() },
    ];

    for (const { label, input } of missingAttemptInputs) {
      delete input.attempt;
      const parsed = parseEvent(input);
      assert.equal(parsed.ok, false, `${label} without attempt should fail`);
      assert.equal(parsed.problems.length, 1, `${label} should have one problem`);
      assert.ok(
        parsed.problems[0]?.includes('attempt'),
        `${label} problem should name attempt`,
      );
    }
  });
});

describe('parseReceipt', () => {
  it('parses a valid receipt, sets file from the argument, and preserves optional criterion only when present', () => {
    const input = makeReceiptInput({
      verdict: 'fail',
      at: VALID_TIMESTAMP_MS,
      findings: [
        { criterion: 'ac-1', detail: 'criterion failed' },
        { detail: 'general note without criterion' },
      ],
    });
    const receiptPath = '/tmp/receipts/node-1-attempt-1.json';
    const parsed = parseReceipt(input, receiptPath);

    assert.equal(parsed.ok, true);
    assert.notEqual(parsed.receipt, input);
    const expected: Receipt = {
      v: 1,
      node: 'node-1',
      attempt: 'attempt-1',
      commit: 'abc1234',
      verdict: 'fail',
      evaluator: 'eval-1',
      at: VALID_TIMESTAMP_MS,
      findings: [
        { criterion: 'ac-1', detail: 'criterion failed' },
        { detail: 'general note without criterion' },
      ],
      file: receiptPath,
    };
    assert.deepEqual(parsed.receipt, expected);
    assert.equal(Object.hasOwn(parsed.receipt.findings[0]!, 'criterion'), true);
    assert.equal(Object.hasOwn(parsed.receipt.findings[1]!, 'criterion'), false);

    for (const verdict of ['pass', 'fail', 'unevaluated'] as const) {
      const verdictParsed = parseReceipt(makeReceiptInput({ verdict }), receiptPath);
      assert.equal(verdictParsed.ok, true);
      assert.equal(verdictParsed.receipt.verdict, verdict);
    }
  });

  it('rejects non-plain-object values', () => {
    for (const invalid of [null, undefined, [], 'receipt', 123]) {
      const parsed = parseReceipt(invalid, 'receipt.json');
      assert.equal(parsed.ok, false);
      assert.ok(parsed.problems.length >= 1);
    }
  });

  it('rejects a receipt with a file key, an invalid verdict "passed", and a findings item with an extra key', () => {
    const withFileKey = parseReceipt(
      makeReceiptInput({ file: 'already-set.json' }),
      'receipt.json',
    );
    assert.equal(withFileKey.ok, false);
    assert.equal(withFileKey.problems.length, 1);
    assert.ok(withFileKey.problems[0]?.includes('file'));

    const withInvalidVerdict = parseReceipt(
      makeReceiptInput({ verdict: 'passed' }),
      'receipt.json',
    );
    assert.equal(withInvalidVerdict.ok, false);
    assert.equal(withInvalidVerdict.problems.length, 1);
    assert.ok(withInvalidVerdict.problems[0]?.includes('verdict'));

    const withExtraFindingKey = parseReceipt(
      makeReceiptInput({
        findings: [{ detail: 'something failed', severity: 'high' }],
      }),
      'receipt.json',
    );
    assert.equal(withExtraFindingKey.ok, false);
    assert.equal(withExtraFindingKey.problems.length, 1);
    assert.ok(withExtraFindingKey.problems[0]?.includes('severity'));
  });

  it('reports receipt problems in contract key order with indexed findings paths', () => {
    const parsed = parseReceipt(
      {
        extra_key: 1,
        v: 2,
        node: '',
        attempt: 'attempt-1',
        commit: 'abc1234',
        verdict: 'pass',
        evaluator: 'eval-1',
        at: VALID_TIMESTAMP,
        findings: [
          { detail: 'ok' },
          { detail: 'also ok' },
          { detail: 404 },
        ],
      },
      'receipt.json',
    );

    assert.equal(parsed.ok, false);
    const expectedMarkers = ['v', 'node', 'findings[2].detail', 'extra_key'];
    assert.equal(parsed.problems.length, expectedMarkers.length);
    for (let index = 0; index < expectedMarkers.length; index += 1) {
      const marker = expectedMarkers[index];
      const problem = parsed.problems[index];
      assert.ok(marker !== undefined);
      assert.ok(
        problem?.includes(marker),
        `problem[${index}] (${String(problem)}) should name "${marker}"`,
      );
    }
  });
});

describe('serializeEvent', () => {
  it('serializes keys in contract order without a trailing newline and omits absent optional keys', () => {
    const startedFull: AttemptStarted = {
      base_commit: 'base111',
      executor: 'codex',
      attempt: 'attempt-1',
      node: 'node-1',
      at: VALID_TIMESTAMP,
      type: 'attempt_started',
      v: 1,
    };
    const startedMinimal: AttemptStarted = {
      executor: 'codex',
      attempt: 'attempt-1',
      node: 'node-1',
      at: VALID_TIMESTAMP,
      type: 'attempt_started',
      v: 1,
    };

    const resultFull: AttemptResult = {
      detail: 'finished cleanly',
      commit: 'def5678',
      outcome: 'reached',
      attempt: 'attempt-1',
      node: 'node-1',
      at: VALID_TIMESTAMP,
      type: 'attempt_result',
      v: 1,
    };
    const resultMinimal: AttemptResult = {
      outcome: 'blocked',
      attempt: 'attempt-1',
      node: 'node-1',
      at: VALID_TIMESTAMP,
      type: 'attempt_result',
      v: 1,
    };

    const activityFull: Activity = {
      detail: 'writing tests',
      pid: 9876,
      kind: 'write',
      attempt: 'attempt-1',
      node: 'node-1',
      at: VALID_TIMESTAMP,
      type: 'activity',
      v: 1,
    };
    const activityMinimal: Activity = {
      kind: 'read',
      attempt: 'attempt-1',
      node: 'node-1',
      at: VALID_TIMESTAMP,
      type: 'activity',
      v: 1,
    };

    const decisionFull: Decision = {
      note: 'approved',
      by: 'sab',
      decision: 'accept',
      attempt: 'attempt-1',
      node: 'node-1',
      at: VALID_TIMESTAMP,
      type: 'decision',
      v: 1,
    };
    const decisionMinimal: Decision = {
      by: 'sab',
      decision: 'defer',
      node: 'node-1',
      at: VALID_TIMESTAMP,
      type: 'decision',
      v: 1,
    };

    const expectations: Array<[JournalEvent, string]> = [
      [
        startedFull,
        '{"v":1,"type":"attempt_started","at":"2026-12-02T08:15:00Z","node":"node-1","attempt":"attempt-1","executor":"codex","base_commit":"base111"}',
      ],
      [
        startedMinimal,
        '{"v":1,"type":"attempt_started","at":"2026-12-02T08:15:00Z","node":"node-1","attempt":"attempt-1","executor":"codex"}',
      ],
      [
        resultFull,
        '{"v":1,"type":"attempt_result","at":"2026-12-02T08:15:00Z","node":"node-1","attempt":"attempt-1","outcome":"reached","commit":"def5678","detail":"finished cleanly"}',
      ],
      [
        resultMinimal,
        '{"v":1,"type":"attempt_result","at":"2026-12-02T08:15:00Z","node":"node-1","attempt":"attempt-1","outcome":"blocked"}',
      ],
      [
        activityFull,
        '{"v":1,"type":"activity","at":"2026-12-02T08:15:00Z","node":"node-1","attempt":"attempt-1","kind":"write","pid":9876,"detail":"writing tests"}',
      ],
      [
        activityMinimal,
        '{"v":1,"type":"activity","at":"2026-12-02T08:15:00Z","node":"node-1","attempt":"attempt-1","kind":"read"}',
      ],
      [
        decisionFull,
        '{"v":1,"type":"decision","at":"2026-12-02T08:15:00Z","node":"node-1","attempt":"attempt-1","decision":"accept","by":"sab","note":"approved"}',
      ],
      [
        decisionMinimal,
        '{"v":1,"type":"decision","at":"2026-12-02T08:15:00Z","node":"node-1","decision":"defer","by":"sab"}',
      ],
    ];

    for (const [event, expectedJson] of expectations) {
      const serialized = serializeEvent(event);
      assert.equal(serialized.endsWith('\n'), false);
      assert.equal(serialized, expectedJson);
    }
  });

  it('round-trips every event type through JSON.parse and parseEvent', () => {
    const events: JournalEvent[] = [
      {
        v: 1,
        type: 'attempt_started',
        at: VALID_TIMESTAMP,
        node: 'node-1',
        attempt: 'attempt-1',
        executor: 'codex',
        base_commit: 'base111',
      },
      {
        v: 1,
        type: 'attempt_result',
        at: VALID_TIMESTAMP_MS,
        node: 'node-1',
        attempt: 'attempt-1',
        outcome: 'reached',
        commit: 'def5678',
        detail: 'ok',
      },
      {
        v: 1,
        type: 'activity',
        at: VALID_TIMESTAMP,
        node: 'node-1',
        attempt: 'attempt-1',
        kind: 'write',
        pid: 1024,
        detail: 'updating module',
      },
      {
        v: 1,
        type: 'decision',
        at: VALID_TIMESTAMP,
        node: 'node-1',
        attempt: 'attempt-1',
        decision: 'accept',
        by: 'sab',
        note: 'verified',
      },
      {
        v: 1,
        type: 'decision',
        at: VALID_TIMESTAMP,
        node: 'node-2',
        decision: 'defer',
        by: 'sab',
      },
    ];

    for (const event of events) {
      const roundTripped = parseEvent(JSON.parse(serializeEvent(event)));
      assert.equal(roundTripped.ok, true);
      assert.deepEqual(roundTripped.event, event);
    }
  });
});
```