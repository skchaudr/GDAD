=== FILE: src/activity.test.ts ===
```ts
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { describe, it } from 'node:test';
import { STUCK_AFTER_MS, activityState, formatAge, pidAlive } from './activity.ts';
import type { Activity, ActivityKind, NodeStatus, State, Timestamp } from './types.ts';

const BASE_TIME_MS = Date.parse('2026-12-02T10:00:00.000Z');

function atOffset(offsetMs: number): Date {
  return new Date(BASE_TIME_MS + offsetMs);
}

function isoOffset(offsetMs: number): Timestamp {
  return new Date(BASE_TIME_MS + offsetMs).toISOString();
}

function makeActivity(
  overrides: {
    at?: Timestamp;
    kind?: ActivityKind;
    pid?: number;
    detail?: string;
  } = {},
): Activity {
  const activity: Activity = {
    v: 1,
    at: overrides.at ?? isoOffset(0),
    node: 'node-1',
    attempt: 'attempt-1',
    type: 'activity',
    kind: overrides.kind ?? 'read',
  };
  if (overrides.pid !== undefined) {
    activity.pid = overrides.pid;
  }
  if (overrides.detail !== undefined) {
    activity.detail = overrides.detail;
  }
  return activity;
}

function makeRunningStatus(
  overrides: {
    lastEventAt?: Timestamp | null;
    lastActivity?: Activity;
  } = {},
): NodeStatus {
  const status: NodeStatus = {
    id: 'node-1',
    state: 'running',
    attempts: 1,
    attempt: 'attempt-1',
    executor: 'executor-1',
    provisional: true,
  };
  if (overrides.lastEventAt !== null) {
    status.lastEventAt = overrides.lastEventAt ?? isoOffset(0);
  }
  if (overrides.lastActivity !== undefined) {
    status.lastActivity = overrides.lastActivity;
  }
  return status;
}

function makeNonRunningStatus(
  state: Exclude<State, 'running'>,
  lastActivity?: Activity,
): NodeStatus {
  const status: NodeStatus = {
    id: 'node-1',
    state,
    attempts: state === 'not_started' ? 0 : 1,
    provisional: state !== 'accepted',
  };
  if (state !== 'not_started') {
    status.attempt = 'attempt-1';
    status.executor = 'executor-1';
    status.lastEventAt = isoOffset(0);
  }
  if (state === 'blocked') {
    status.result = {
      v: 1,
      at: isoOffset(0),
      node: 'node-1',
      attempt: 'attempt-1',
      type: 'attempt_result',
      outcome: 'blocked',
      detail: 'waiting on external input',
    };
  }
  if (state === 'evaluated_pass') {
    status.result = {
      v: 1,
      at: isoOffset(-5_000),
      node: 'node-1',
      attempt: 'attempt-1',
      type: 'attempt_result',
      outcome: 'reached',
      commit: 'abc1234',
    };
    status.receipt = {
      v: 1,
      node: 'node-1',
      attempt: 'attempt-1',
      commit: 'abc1234',
      verdict: 'pass',
      evaluator: 'evaluator-1',
      at: isoOffset(0),
      findings: [],
      file: '/tmp/receipt.json',
    };
  }
  if (lastActivity !== undefined) {
    status.lastActivity = lastActivity;
  }
  return status;
}

function createLivenessSpy(result: boolean): {
  isAlive: (pid: number) => boolean;
  calls: number[];
} {
  const calls: number[] = [];
  return {
    calls,
    isAlive: (pid: number): boolean => {
      calls.push(pid);
      return result;
    },
  };
}

describe('STUCK_AFTER_MS', () => {
  it('equals 90_000 ms', () => {
    assert.equal(STUCK_AFTER_MS, 90_000);
  });
});

describe('activityState', () => {
  it('returns null and does not call isAlive for non-running states', () => {
    const nonRunningStates: Array<Exclude<State, 'running'>> = [
      'not_started',
      'evaluated_pass',
      'blocked',
    ];

    for (const state of nonRunningStates) {
      const spy = createLivenessSpy(false);
      const status = makeNonRunningStatus(
        state,
        state === 'not_started' ? undefined : makeActivity({ kind: 'write', pid: 12345 }),
      );

      assert.equal(activityState(status, atOffset(10_000), spy.isAlive), null);
      assert.deepEqual(spy.calls, []);
    }
  });

  it('returns writing for recent write activity', () => {
    const spy = createLivenessSpy(true);
    const status = makeRunningStatus({
      lastEventAt: isoOffset(0),
      lastActivity: makeActivity({ at: isoOffset(0), kind: 'write' }),
    });

    assert.equal(activityState(status, atOffset(10_000), spy.isAlive), 'writing');
  });

  it('returns thinking for recent read activity', () => {
    const spy = createLivenessSpy(true);
    const status = makeRunningStatus({
      lastEventAt: isoOffset(0),
      lastActivity: makeActivity({ at: isoOffset(0), kind: 'read' }),
    });

    assert.equal(activityState(status, atOffset(10_000), spy.isAlive), 'thinking');
  });

  it('returns thinking for recent other activity', () => {
    const spy = createLivenessSpy(true);
    const status = makeRunningStatus({
      lastEventAt: isoOffset(0),
      lastActivity: makeActivity({ at: isoOffset(0), kind: 'other' }),
    });

    assert.equal(activityState(status, atOffset(10_000), spy.isAlive), 'thinking');
  });

  it('returns thinking when running with no activity yet', () => {
    const spy = createLivenessSpy(true);
    const status = makeRunningStatus({
      lastEventAt: isoOffset(0),
    });

    assert.equal(activityState(status, atOffset(10_000), spy.isAlive), 'thinking');
  });

  it('returns stuck when last event is 91 s before now', () => {
    const spy = createLivenessSpy(true);
    const status = makeRunningStatus({
      lastEventAt: isoOffset(0),
      lastActivity: makeActivity({ at: isoOffset(0), kind: 'write' }),
    });

    assert.equal(activityState(status, atOffset(91_000), spy.isAlive), 'stuck');
  });

  it('is not stuck when last event is exactly 90 s before now', () => {
    const spy = createLivenessSpy(true);
    const writeStatus = makeRunningStatus({
      lastEventAt: isoOffset(0),
      lastActivity: makeActivity({ at: isoOffset(0), kind: 'write' }),
    });
    const noActivityStatus = makeRunningStatus({
      lastEventAt: isoOffset(0),
    });

    assert.equal(activityState(writeStatus, atOffset(STUCK_AFTER_MS), spy.isAlive), 'writing');
    assert.equal(activityState(noActivityStatus, atOffset(STUCK_AFTER_MS), spy.isAlive), 'thinking');
  });

  it('treats missing lastEventAt as age 0', () => {
    const spy = createLivenessSpy(true);
    const status = makeRunningStatus({
      lastEventAt: null,
      lastActivity: makeActivity({ kind: 'write' }),
    });

    assert.equal(activityState(status, atOffset(300_000), spy.isAlive), 'writing');
  });

  it('returns dead when pid is not alive, even if last event is recent, calling isAlive once', () => {
    const spy = createLivenessSpy(false);
    const status = makeRunningStatus({
      lastEventAt: isoOffset(0),
      lastActivity: makeActivity({ at: isoOffset(0), kind: 'write', pid: 4242 }),
    });

    assert.equal(activityState(status, atOffset(5_000), spy.isAlive), 'dead');
    assert.deepEqual(spy.calls, [4242]);
  });

  it('returns dead before stuck when pid is not alive and last event is stale', () => {
    const spy = createLivenessSpy(false);
    const status = makeRunningStatus({
      lastEventAt: isoOffset(0),
      lastActivity: makeActivity({ at: isoOffset(0), kind: 'write', pid: 4242 }),
    });

    assert.equal(activityState(status, atOffset(120_000), spy.isAlive), 'dead');
    assert.deepEqual(spy.calls, [4242]);
  });

  it('falls through to writing, thinking, or stuck when pid is alive, calling isAlive once', () => {
    const writeSpy = createLivenessSpy(true);
    const writeStatus = makeRunningStatus({
      lastEventAt: isoOffset(0),
      lastActivity: makeActivity({ at: isoOffset(0), kind: 'write', pid: 7001 }),
    });
    assert.equal(activityState(writeStatus, atOffset(10_000), writeSpy.isAlive), 'writing');
    assert.deepEqual(writeSpy.calls, [7001]);

    const readSpy = createLivenessSpy(true);
    const readStatus = makeRunningStatus({
      lastEventAt: isoOffset(0),
      lastActivity: makeActivity({ at: isoOffset(0), kind: 'read', pid: 7002 }),
    });
    assert.equal(activityState(readStatus, atOffset(10_000), readSpy.isAlive), 'thinking');
    assert.deepEqual(readSpy.calls, [7002]);

    const stuckSpy = createLivenessSpy(true);
    const stuckStatus = makeRunningStatus({
      lastEventAt: isoOffset(0),
      lastActivity: makeActivity({ at: isoOffset(0), kind: 'write', pid: 7003 }),
    });
    assert.equal(activityState(stuckStatus, atOffset(91_000), stuckSpy.isAlive), 'stuck');
    assert.deepEqual(stuckSpy.calls, [7003]);
  });

  it('does not call isAlive when there is no pid', () => {
    const noPidSpy = createLivenessSpy(false);
    const withActivity = makeRunningStatus({
      lastEventAt: isoOffset(0),
      lastActivity: makeActivity({ at: isoOffset(0), kind: 'write' }),
    });
    assert.equal(activityState(withActivity, atOffset(5_000), noPidSpy.isAlive), 'writing');
    assert.deepEqual(noPidSpy.calls, []);

    const noActivitySpy = createLivenessSpy(false);
    const withoutActivity = makeRunningStatus({
      lastEventAt: isoOffset(0),
    });
    assert.equal(activityState(withoutActivity, atOffset(5_000), noActivitySpy.isAlive), 'thinking');
    assert.deepEqual(noActivitySpy.calls, []);
  });
});

describe('formatAge', () => {
  it('formats all contract boundary examples', () => {
    const cases: Array<[number, string]> = [
      [0, '0s'],
      [59_999, '59s'],
      [60_000, '1m'],
      [3_599_999, '59m'],
      [3_600_000, '1h'],
      [172_799_999, '47h'],
      [172_800_000, '2d'],
    ];

    for (const [ms, expected] of cases) {
      assert.equal(formatAge(ms), expected);
    }
  });

  it('treats negative durations as 0s', () => {
    assert.equal(formatAge(-1), '0s');
    assert.equal(formatAge(-60_000), '0s');
  });
});

describe('pidAlive', () => {
  it('returns true for the current process pid', () => {
    assert.equal(pidAlive(process.pid), true);
  });

  it('returns false for an exited child process pid', () => {
    const child = spawnSync(process.execPath, ['-e', '']);
    assert.equal(child.error, undefined);
    assert.ok(typeof child.pid === 'number', 'expected spawned child to have a numeric pid');
    assert.equal(pidAlive(child.pid), false);
  });
});
```