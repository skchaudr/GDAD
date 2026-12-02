=== FILE: src/status.test.ts ===
```ts
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { derive, releases } from './status.ts';
import type {
  Activity,
  AttemptResult,
  AttemptStarted,
  Decision,
  JournalEvent,
  NodeStatus,
  Receipt,
  State,
} from './types.ts';

function makeAttemptStarted(
  node: string,
  attempt: string,
  overrides: Partial<Omit<AttemptStarted, 'v' | 'type' | 'node' | 'attempt'>> = {},
): AttemptStarted {
  return {
    v: 1,
    type: 'attempt_started',
    at: '2026-12-02T08:00:00Z',
    node,
    attempt,
    executor: 'codex',
    base_commit: 'base000',
    ...overrides,
  };
}

function makeAttemptResult(
  node: string,
  attempt: string,
  outcome: AttemptResult['outcome'],
  overrides: Partial<Omit<AttemptResult, 'v' | 'type' | 'node' | 'attempt' | 'outcome'>> = {},
): AttemptResult {
  return {
    v: 1,
    type: 'attempt_result',
    at: '2026-12-02T08:10:00Z',
    node,
    attempt,
    outcome,
    ...overrides,
  };
}

function makeActivity(
  node: string,
  attempt: string,
  kind: Activity['kind'],
  overrides: Partial<Omit<Activity, 'v' | 'type' | 'node' | 'attempt' | 'kind'>> = {},
): Activity {
  return {
    v: 1,
    type: 'activity',
    at: '2026-12-02T08:05:00Z',
    node,
    attempt,
    kind,
    pid: 12345,
    detail: 'working',
    ...overrides,
  };
}

function makeDecision(
  node: string,
  decision: Decision['decision'],
  overrides: Partial<Omit<Decision, 'v' | 'type' | 'node' | 'decision'>> = {},
): Decision {
  return {
    v: 1,
    type: 'decision',
    at: '2026-12-02T08:30:00Z',
    node,
    decision,
    by: 'sab',
    note: 'reviewed',
    ...overrides,
  };
}

function makeReceipt(
  node: string,
  attempt: string,
  commit: string,
  verdict: Receipt['verdict'],
  overrides: Partial<Omit<Receipt, 'v' | 'node' | 'attempt' | 'commit' | 'verdict'>> = {},
): Receipt {
  return {
    v: 1,
    node,
    attempt,
    commit,
    verdict,
    evaluator: 'eval-v1',
    at: '2026-12-02T08:20:00Z',
    findings: [],
    file: `receipts/${node}-${attempt}.json`,
    ...overrides,
  };
}

function makeStatus(state: State): NodeStatus {
  return {
    id: 'n1',
    state,
    attempts: state === 'not_started' ? 0 : 1,
    provisional: state !== 'accepted',
  };
}

function deepFreeze<T>(value: T): T {
  if (value !== null && typeof value === 'object') {
    Object.freeze(value);
    for (const propertyValue of Object.values(value as Record<string, unknown>)) {
      deepFreeze(propertyValue);
    }
  }
  return value;
}

describe('derive', () => {
  it('returns not_started for every node in ascending id order when there are no events', () => {
    const nodeIds = ['n10', 'n2', 'B', 'a'];
    const { statuses, findings } = derive(nodeIds, [], []);

    assert.deepEqual(findings, []);
    // JavaScript default string order (code units), not localeCompare.
    assert.deepEqual([...statuses.keys()], ['B', 'a', 'n10', 'n2']);

    for (const id of ['B', 'a', 'n10', 'n2']) {
      const status = statuses.get(id);
      assert.ok(status);
      assert.equal(status.id, id);
      assert.equal(status.state, 'not_started');
      assert.equal(status.attempts, 0);
      assert.equal(status.provisional, true);
      assert.equal(status.attempt, undefined);
      assert.equal(status.executor, undefined);
      assert.equal(status.result, undefined);
      assert.equal(status.receipt, undefined);
      assert.equal(status.decision, undefined);
      assert.equal(status.lastActivity, undefined);
      assert.equal(status.lastEventAt, undefined);
    }
  });

  it('derives running status from attempt_started only', () => {
    const started = makeAttemptStarted('n1', 'a1', {
      executor: 'claude-code',
      at: '2026-12-02T08:01:00Z',
    });
    const { statuses, findings } = derive(['n1'], [started], []);

    assert.deepEqual(findings, []);
    const status = statuses.get('n1');
    assert.ok(status);
    assert.equal(status.state, 'running');
    assert.equal(status.attempts, 1);
    assert.equal(status.attempt, 'a1');
    assert.equal(status.executor, 'claude-code');
    assert.equal(status.lastEventAt, '2026-12-02T08:01:00Z');
    assert.equal(status.provisional, true);
    assert.equal(status.result, undefined);
    assert.equal(status.receipt, undefined);
    assert.equal(status.decision, undefined);
    assert.equal(status.lastActivity, undefined);
  });

  it('derives blocked for a blocked result and awaiting_evaluation for a reached result without a receipt', () => {
    const blockedResult = makeAttemptResult('n1', 'a1', 'blocked', {
      at: '2026-12-02T08:11:00Z',
      detail: 'waiting on dependency',
    });
    const reachedResult = makeAttemptResult('n2', 'a1', 'reached', {
      at: '2026-12-02T08:12:00Z',
      commit: 'commit-n2',
    });
    const events: JournalEvent[] = [
      makeAttemptStarted('n1', 'a1'),
      blockedResult,
      makeAttemptStarted('n2', 'a1'),
      reachedResult,
    ];

    const { statuses, findings } = derive(['n1', 'n2'], events, []);

    assert.deepEqual(findings, []);

    const blockedStatus = statuses.get('n1');
    assert.ok(blockedStatus);
    assert.equal(blockedStatus.state, 'blocked');
    assert.deepEqual(blockedStatus.result, blockedResult);
    assert.equal(blockedStatus.lastEventAt, blockedResult.at);
    assert.equal(blockedStatus.provisional, true);

    const awaitingStatus = statuses.get('n2');
    assert.ok(awaitingStatus);
    assert.equal(awaitingStatus.state, 'awaiting_evaluation');
    assert.deepEqual(awaitingStatus.result, reachedResult);
    assert.equal(awaitingStatus.receipt, undefined);
    assert.equal(awaitingStatus.lastEventAt, reachedResult.at);
    assert.equal(awaitingStatus.provisional, true);
  });

  it('keeps blocked state even when a receipt exists for the attempt', () => {
    const blockedResult = makeAttemptResult('n1', 'a1', 'blocked', { commit: 'c1' });
    const receipt = makeReceipt('n1', 'a1', 'c1', 'pass');
    const { statuses, findings } = derive(
      ['n1'],
      [makeAttemptStarted('n1', 'a1'), blockedResult],
      [receipt],
    );

    assert.deepEqual(findings, []);
    const status = statuses.get('n1');
    assert.ok(status);
    assert.equal(status.state, 'blocked');
    assert.deepEqual(status.result, blockedResult);
    assert.deepEqual(status.receipt, receipt);
  });

  it('derives evaluated_pass, evaluated_fail, and unevaluated for matching receipts', () => {
    const events: JournalEvent[] = [
      makeAttemptStarted('n1', 'a1'),
      makeAttemptResult('n1', 'a1', 'reached', { commit: 'c1' }),
      makeAttemptStarted('n2', 'a1'),
      makeAttemptResult('n2', 'a1', 'reached', { commit: 'c2' }),
      makeAttemptStarted('n3', 'a1'),
      makeAttemptResult('n3', 'a1', 'reached', { commit: 'c3' }),
    ];
    const passReceipt = makeReceipt('n1', 'a1', 'c1', 'pass');
    const failReceipt = makeReceipt('n2', 'a1', 'c2', 'fail', {
      findings: [{ criterion: 'c1', detail: 'assertion failed' }],
    });
    const unevaluatedReceipt = makeReceipt('n3', 'a1', 'c3', 'unevaluated');

    const { statuses, findings } = derive(
      ['n1', 'n2', 'n3'],
      events,
      [passReceipt, failReceipt, unevaluatedReceipt],
    );

    assert.deepEqual(findings, []);

    const passStatus = statuses.get('n1');
    assert.ok(passStatus);
    assert.equal(passStatus.state, 'evaluated_pass');
    assert.deepEqual(passStatus.receipt, passReceipt);
    assert.equal(passStatus.provisional, true);

    const failStatus = statuses.get('n2');
    assert.ok(failStatus);
    assert.equal(failStatus.state, 'evaluated_fail');
    assert.deepEqual(failStatus.receipt, failReceipt);
    assert.equal(failStatus.provisional, true);

    const unevaluatedStatus = statuses.get('n3');
    assert.ok(unevaluatedStatus);
    assert.equal(unevaluatedStatus.state, 'unevaluated');
    assert.deepEqual(unevaluatedStatus.receipt, unevaluatedReceipt);
    assert.equal(unevaluatedStatus.provisional, true);
  });

  it('derives unmatched_receipt and preserves receipt when commit differs from result', () => {
    const result = makeAttemptResult('n1', 'a1', 'reached', { commit: 'commit-new' });
    const receipt = makeReceipt('n1', 'a1', 'commit-old', 'pass');

    const { statuses, findings } = derive(
      ['n1'],
      [makeAttemptStarted('n1', 'a1'), result],
      [receipt],
    );

    assert.deepEqual(findings, []);
    const status = statuses.get('n1');
    assert.ok(status);
    assert.equal(status.state, 'unmatched_receipt');
    assert.deepEqual(status.receipt, receipt);
    assert.deepEqual(status.result, result);
    assert.equal(status.provisional, true);
  });

  it('chooses the receipt with the greatest Date.parse(at) and breaks ties by array order', () => {
    const events: JournalEvent[] = [
      makeAttemptStarted('n1', 'a1'),
      makeAttemptResult('n1', 'a1', 'reached', { commit: 'c1' }),
      makeAttemptStarted('n2', 'a1'),
      makeAttemptResult('n2', 'a1', 'reached', { commit: 'c2' }),
    ];

    const laterTimestampReceipt = makeReceipt('n1', 'a1', 'c1', 'pass', {
      at: '2026-12-02T09:05:00Z',
      file: 'receipts/n1-later.json',
    });
    const earlierTimestampReceipt = makeReceipt('n1', 'a1', 'c1', 'fail', {
      at: '2026-12-02T09:00:00Z',
      file: 'receipts/n1-earlier.json',
    });

    const firstTiedReceipt = makeReceipt('n2', 'a1', 'c2', 'fail', {
      at: '2026-12-02T09:00:00Z',
      file: 'receipts/n2-first.json',
    });
    const secondTiedReceipt = makeReceipt('n2', 'a1', 'c2', 'pass', {
      at: '2026-12-02T09:00:00.000Z',
      file: 'receipts/n2-second.json',
    });

    const { statuses, findings } = derive(
      ['n1', 'n2'],
      events,
      [laterTimestampReceipt, earlierTimestampReceipt, firstTiedReceipt, secondTiedReceipt],
    );

    assert.deepEqual(findings, []);

    const byTimestamp = statuses.get('n1');
    assert.ok(byTimestamp);
    assert.equal(byTimestamp.state, 'evaluated_pass');
    assert.deepEqual(byTimestamp.receipt, laterTimestampReceipt);

    const byTieBreaker = statuses.get('n2');
    assert.ok(byTieBreaker);
    assert.equal(byTieBreaker.state, 'evaluated_pass');
    assert.deepEqual(byTieBreaker.receipt, secondTiedReceipt);
  });

  it('applies attempt decisions with precedence over evaluation and running states', () => {
    const acceptDecision = makeDecision('n1', 'accept', {
      attempt: 'a1',
      at: '2026-12-02T08:30:00Z',
    });
    const rejectAfterPass = makeDecision('n2', 'reject', {
      attempt: 'a1',
      at: '2026-12-02T08:31:00Z',
    });
    const earlierDecision = makeDecision('n3', 'reject', {
      attempt: 'a1',
      at: '2026-12-02T08:40:00Z',
    });
    // Earlier timestamp placed later in the array verifies journal order takes precedence over `at`.
    const laterDecision = makeDecision('n3', 'accept', {
      attempt: 'a1',
      at: '2026-12-02T08:35:00Z',
    });
    const abandonRunning = makeDecision('n4', 'abandon', {
      attempt: 'a1',
      at: '2026-12-02T08:32:00Z',
    });
    const deferRunning = makeDecision('n5', 'defer', {
      attempt: 'a1',
      at: '2026-12-02T08:33:00Z',
    });

    const passReceiptN1 = makeReceipt('n1', 'a1', 'c1', 'pass');
    const passReceiptN2 = makeReceipt('n2', 'a1', 'c2', 'pass');

    const events: JournalEvent[] = [
      makeAttemptStarted('n1', 'a1'),
      makeAttemptResult('n1', 'a1', 'reached', { commit: 'c1' }),
      acceptDecision,
      makeAttemptStarted('n2', 'a1'),
      makeAttemptResult('n2', 'a1', 'reached', { commit: 'c2' }),
      rejectAfterPass,
      makeAttemptStarted('n3', 'a1'),
      earlierDecision,
      laterDecision,
      makeAttemptStarted('n4', 'a1'),
      abandonRunning,
      makeAttemptStarted('n5', 'a1'),
      deferRunning,
    ];

    const { statuses, findings } = derive(
      ['n1', 'n2', 'n3', 'n4', 'n5'],
      events,
      [passReceiptN1, passReceiptN2],
    );

    assert.deepEqual(findings, []);

    const acceptedStatus = statuses.get('n1');
    assert.ok(acceptedStatus);
    assert.equal(acceptedStatus.state, 'accepted');
    assert.equal(acceptedStatus.provisional, false);
    assert.deepEqual(acceptedStatus.decision, acceptDecision);
    assert.deepEqual(acceptedStatus.receipt, passReceiptN1);
    assert.equal(acceptedStatus.lastEventAt, acceptDecision.at);

    const rejectedStatus = statuses.get('n2');
    assert.ok(rejectedStatus);
    assert.equal(rejectedStatus.state, 'rejected');
    assert.equal(rejectedStatus.provisional, true);
    assert.deepEqual(rejectedStatus.receipt, passReceiptN2);
    assert.deepEqual(rejectedStatus.decision, rejectAfterPass);

    const replacedStatus = statuses.get('n3');
    assert.ok(replacedStatus);
    assert.equal(replacedStatus.state, 'accepted');
    assert.equal(replacedStatus.provisional, false);
    assert.deepEqual(replacedStatus.decision, laterDecision);

    const abandonedStatus = statuses.get('n4');
    assert.ok(abandonedStatus);
    assert.equal(abandonedStatus.state, 'abandoned');
    assert.equal(abandonedStatus.provisional, true);
    assert.deepEqual(abandonedStatus.decision, abandonRunning);

    const deferredStatus = statuses.get('n5');
    assert.ok(deferredStatus);
    assert.equal(deferredStatus.state, 'deferred');
    assert.equal(deferredStatus.provisional, true);
    assert.deepEqual(deferredStatus.decision, deferRunning);
  });

  it('follows only the latest attempt when a second attempt starts', () => {
    const secondStart = makeAttemptStarted('n1', 'a2', {
      executor: 'gemini',
      at: '2026-12-02T09:00:00Z',
    });
    const events: JournalEvent[] = [
      makeAttemptStarted('n1', 'a1', { executor: 'codex', at: '2026-12-02T08:00:00Z' }),
      makeActivity('n1', 'a1', 'write', { at: '2026-12-02T08:05:00Z' }),
      makeAttemptResult('n1', 'a1', 'reached', { commit: 'c1', at: '2026-12-02T08:10:00Z' }),
      makeDecision('n1', 'reject', { attempt: 'a1', at: '2026-12-02T08:20:00Z' }),
      secondStart,
      // Late events for an earlier registered attempt are valid but must not affect the latest attempt.
      makeActivity('n1', 'a1', 'other', { at: '2026-12-02T09:05:00Z' }),
    ];
    const firstAttemptReceipt = makeReceipt('n1', 'a1', 'c1', 'pass');

    const { statuses, findings } = derive(['n1'], events, [firstAttemptReceipt]);

    assert.deepEqual(findings, []);
    const status = statuses.get('n1');
    assert.ok(status);
    assert.equal(status.state, 'running');
    assert.equal(status.attempts, 2);
    assert.equal(status.attempt, 'a2');
    assert.equal(status.executor, 'gemini');
    assert.equal(status.result, undefined);
    assert.equal(status.receipt, undefined);
    assert.equal(status.decision, undefined);
    assert.equal(status.lastActivity, undefined);
    assert.equal(status.lastEventAt, secondStart.at);
    assert.equal(status.provisional, true);
  });

  it('handles decisions without an attempt before any run, after a result, and before a new attempt', () => {
    const deferWithoutAttempt = makeDecision('n1', 'defer', { at: '2026-12-02T08:00:00Z' });
    const acceptWithoutAttempt = makeDecision('n2', 'accept', { at: '2026-12-02T08:01:00Z' });
    const reachedN3 = makeAttemptResult('n3', 'a1', 'reached', {
      commit: 'c3',
      at: '2026-12-02T08:10:00Z',
    });
    const deferAfterResult = makeDecision('n3', 'defer', { at: '2026-12-02T08:20:00Z' });
    const deferBeforeStart = makeDecision('n4', 'defer', { at: '2026-12-02T08:00:00Z' });
    const startAfterDefer = makeAttemptStarted('n4', 'a1', { at: '2026-12-02T08:05:00Z' });

    const events: JournalEvent[] = [
      deferWithoutAttempt,
      acceptWithoutAttempt,
      makeAttemptStarted('n3', 'a1', { at: '2026-12-02T08:00:00Z' }),
      reachedN3,
      deferAfterResult,
      deferBeforeStart,
      startAfterDefer,
    ];

    const { statuses, findings } = derive(['n1', 'n2', 'n3', 'n4'], events, []);

    assert.deepEqual(findings, []);

    const deferredNoAttempt = statuses.get('n1');
    assert.ok(deferredNoAttempt);
    assert.equal(deferredNoAttempt.state, 'deferred');
    assert.equal(deferredNoAttempt.attempts, 0);
    assert.deepEqual(deferredNoAttempt.decision, deferWithoutAttempt);
    assert.equal(deferredNoAttempt.attempt, undefined);
    assert.equal(deferredNoAttempt.executor, undefined);
    assert.equal(deferredNoAttempt.result, undefined);
    assert.equal(deferredNoAttempt.receipt, undefined);
    assert.equal(deferredNoAttempt.lastActivity, undefined);
    assert.equal(deferredNoAttempt.lastEventAt, undefined);
    assert.equal(deferredNoAttempt.provisional, true);

    const acceptedNoAttempt = statuses.get('n2');
    assert.ok(acceptedNoAttempt);
    assert.equal(acceptedNoAttempt.state, 'accepted');
    assert.equal(acceptedNoAttempt.attempts, 0);
    assert.deepEqual(acceptedNoAttempt.decision, acceptWithoutAttempt);
    assert.equal(acceptedNoAttempt.attempt, undefined);
    assert.equal(acceptedNoAttempt.provisional, false);

    const overriddenAttempt = statuses.get('n3');
    assert.ok(overriddenAttempt);
    assert.equal(overriddenAttempt.state, 'deferred');
    assert.deepEqual(overriddenAttempt.decision, deferAfterResult);
    assert.deepEqual(overriddenAttempt.result, reachedN3);
    assert.equal(overriddenAttempt.lastEventAt, reachedN3.at);
    assert.equal(overriddenAttempt.provisional, true);

    const startedAfterDecision = statuses.get('n4');
    assert.ok(startedAfterDecision);
    assert.equal(startedAfterDecision.state, 'running');
    assert.equal(startedAfterDecision.attempts, 1);
    assert.equal(startedAfterDecision.attempt, 'a1');
    assert.equal(startedAfterDecision.decision, undefined);
    assert.equal(startedAfterDecision.lastEventAt, startAfterDefer.at);
    assert.equal(startedAfterDecision.provisional, true);
  });

  it('sets lastActivity to the last activity event in array order and updates lastEventAt', () => {
    const firstActivity = makeActivity('n1', 'a1', 'read', {
      at: '2026-12-02T08:05:00Z',
      detail: 'reading spec',
    });
    const secondActivity = makeActivity('n1', 'a1', 'write', {
      at: '2026-12-02T08:04:00Z',
      detail: 'writing code',
    });

    const { statuses, findings } = derive(
      ['n1'],
      [makeAttemptStarted('n1', 'a1', { at: '2026-12-02T08:00:00Z' }), firstActivity, secondActivity],
      [],
    );

    assert.deepEqual(findings, []);
    const status = statuses.get('n1');
    assert.ok(status);
    assert.deepEqual(status.lastActivity, secondActivity);
    assert.equal(status.lastEventAt, secondActivity.at);
  });

  it('reports unknown_node, orphan_record, and bad_record event findings without altering status', () => {
    const unknownEvent = makeAttemptStarted('ghost', 'a1', { at: '2026-12-02T08:00:00Z' });
    const neverStartedResult = makeAttemptResult('n1', 'never', 'reached', {
      commit: 'c-never',
      at: '2026-12-02T08:01:00Z',
    });
    const earlyResult = makeAttemptResult('n1', 'a1', 'reached', {
      commit: 'c-early',
      at: '2026-12-02T08:02:00Z',
    });
    const firstStart = makeAttemptStarted('n1', 'a1', {
      executor: 'first-exec',
      at: '2026-12-02T08:03:00Z',
    });
    const repeatedStart = makeAttemptStarted('n1', 'a1', {
      executor: 'second-exec',
      at: '2026-12-02T08:04:00Z',
    });

    const { statuses, findings } = derive(
      ['n1'],
      [unknownEvent, neverStartedResult, earlyResult, firstStart, repeatedStart],
      [],
    );

    assert.equal(findings.length, 4);

    const finding0 = findings[0];
    assert.ok(finding0);
    assert.equal(finding0.kind, 'unknown_node');
    assert.deepEqual(finding0.nodes, ['ghost']);
    assert.ok(finding0.detail.includes('attempt_started'));
    assert.ok(finding0.detail.includes('a1'));

    const finding1 = findings[1];
    assert.ok(finding1);
    assert.equal(finding1.kind, 'orphan_record');
    assert.deepEqual(finding1.nodes, ['n1']);

    const finding2 = findings[2];
    assert.ok(finding2);
    assert.equal(finding2.kind, 'orphan_record');
    assert.deepEqual(finding2.nodes, ['n1']);

    const finding3 = findings[3];
    assert.ok(finding3);
    assert.equal(finding3.kind, 'bad_record');
    assert.deepEqual(finding3.nodes, ['n1']);
    assert.equal(finding3.detail, 'attempt a1 of n1 started twice');

    const status = statuses.get('n1');
    assert.ok(status);
    assert.equal(status.state, 'running');
    assert.equal(status.attempts, 1);
    assert.equal(status.attempt, 'a1');
    assert.equal(status.executor, 'first-exec');
    assert.equal(status.result, undefined);
    assert.equal(status.lastEventAt, firstStart.at);
  });

  it('reports unknown_node and orphan_record for receipts without altering status', () => {
    const reached = makeAttemptResult('n1', 'a1', 'reached', { commit: 'c1' });
    const unknownNodeReceipt = makeReceipt('ghost', 'a1', 'c1', 'pass');
    const orphanAttemptReceipt = makeReceipt('n1', 'missing-attempt', 'c1', 'pass');

    const { statuses, findings } = derive(
      ['n1'],
      [makeAttemptStarted('n1', 'a1'), reached],
      [unknownNodeReceipt, orphanAttemptReceipt],
    );

    assert.equal(findings.length, 2);

    const finding0 = findings[0];
    assert.ok(finding0);
    assert.equal(finding0.kind, 'unknown_node');
    assert.deepEqual(finding0.nodes, ['ghost']);

    const finding1 = findings[1];
    assert.ok(finding1);
    assert.equal(finding1.kind, 'orphan_record');
    assert.deepEqual(finding1.nodes, ['n1']);

    const status = statuses.get('n1');
    assert.ok(status);
    assert.equal(status.state, 'awaiting_evaluation');
    assert.equal(status.receipt, undefined);
  });

  it('returns event findings in array order followed by receipt findings in array order', () => {
    const events: JournalEvent[] = [
      makeAttemptStarted('n1', 'a1', { at: '2026-12-02T09:00:00Z' }),
      makeAttemptResult('unknown-ev', 'a1', 'reached', { at: '2026-12-02T09:01:00Z' }),
      makeActivity('n1', 'missing-a', 'read', { at: '2026-12-02T09:02:00Z' }),
      makeAttemptStarted('n1', 'a1', { at: '2026-12-02T09:03:00Z' }),
    ];
    const receipts: Receipt[] = [
      // Earlier timestamps than the events confirm findings are grouped by source, not sorted by `at`.
      makeReceipt('n1', 'missing-r', 'c1', 'pass', { at: '2026-12-02T07:00:00Z' }),
      makeReceipt('unknown-r', 'a1', 'c1', 'fail', { at: '2026-12-02T07:01:00Z' }),
    ];

    const { findings } = derive(['n1'], events, receipts);

    assert.deepEqual(
      findings.map((finding) => ({ kind: finding.kind, nodes: finding.nodes })),
      [
        { kind: 'unknown_node', nodes: ['unknown-ev'] },
        { kind: 'orphan_record', nodes: ['n1'] },
        { kind: 'bad_record', nodes: ['n1'] },
        { kind: 'orphan_record', nodes: ['n1'] },
        { kind: 'unknown_node', nodes: ['unknown-r'] },
      ],
    );
  });

  it('does not mutate nodeIds, events, or receipts', () => {
    const nodeIds = ['n2', 'n1'];
    const events: JournalEvent[] = [
      makeAttemptStarted('n1', 'a1'),
      makeActivity('n1', 'a1', 'write'),
      makeAttemptResult('n1', 'a1', 'reached', { commit: 'c1' }),
      makeDecision('n2', 'defer'),
    ];
    const receipts: Receipt[] = [
      makeReceipt('n1', 'a1', 'c1', 'pass', {
        findings: [{ criterion: 'c1', detail: 'ok' }],
      }),
    ];

    const nodeIdsSnapshot = structuredClone(nodeIds);
    const eventsSnapshot = structuredClone(events);
    const receiptsSnapshot = structuredClone(receipts);

    deepFreeze(nodeIds);
    deepFreeze(events);
    deepFreeze(receipts);

    derive(nodeIds, events, receipts);

    assert.deepEqual(nodeIds, nodeIdsSnapshot);
    assert.deepEqual(events, eventsSnapshot);
    assert.deepEqual(receipts, receiptsSnapshot);
  });
});

describe('releases', () => {
  it('returns true for accepted and evaluated_pass and false for every other state', () => {
    const expectedByState: Record<State, boolean> = {
      not_started: false,
      running: false,
      blocked: false,
      awaiting_evaluation: false,
      unmatched_receipt: false,
      evaluated_pass: true,
      evaluated_fail: false,
      unevaluated: false,
      accepted: true,
      rejected: false,
      deferred: false,
      abandoned: false,
    };

    for (const [state, expected] of Object.entries(expectedByState) as [State, boolean][]) {
      assert.equal(
        releases(makeStatus(state)),
        expected,
        `expected releases(${state}) to be ${String(expected)}`,
      );
    }
  });

  it('stops releasing when an evaluated pass is later rejected', () => {
    const baseEvents: JournalEvent[] = [
      makeAttemptStarted('n1', 'a1'),
      makeAttemptResult('n1', 'a1', 'reached', { commit: 'c1' }),
    ];
    const receipts: Receipt[] = [makeReceipt('n1', 'a1', 'c1', 'pass')];

    const passedStatus = derive(['n1'], baseEvents, receipts).statuses.get('n1');
    assert.ok(passedStatus);
    assert.equal(releases(passedStatus), true);

    const rejectedStatus = derive(
      ['n1'],
      [...baseEvents, makeDecision('n1', 'reject', { attempt: 'a1' })],
      receipts,
    ).statuses.get('n1');
    assert.ok(rejectedStatus);
    assert.equal(releases(rejectedStatus), false);
  });
});
```