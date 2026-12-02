=== FILE: src/records.ts ===
```ts
import type {
  Activity,
  ActivityKind,
  AttemptResult,
  AttemptStarted,
  Decision,
  DecisionKind,
  JournalEvent,
  Receipt,
  ReceiptFinding,
  Verdict,
} from './types.ts';

const TIMESTAMP_PATTERN = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,3})?Z$/;

const ATTEMPT_STARTED_KEYS = new Set<string>([
  'v',
  'type',
  'at',
  'node',
  'attempt',
  'executor',
  'base_commit',
]);

const ATTEMPT_RESULT_KEYS = new Set<string>([
  'v',
  'type',
  'at',
  'node',
  'attempt',
  'outcome',
  'commit',
  'detail',
]);

const ACTIVITY_KEYS = new Set<string>([
  'v',
  'type',
  'at',
  'node',
  'attempt',
  'kind',
  'pid',
  'detail',
]);

const DECISION_KEYS = new Set<string>([
  'v',
  'type',
  'at',
  'node',
  'attempt',
  'decision',
  'by',
  'note',
]);

const RECEIPT_KEYS = new Set<string>([
  'v',
  'node',
  'attempt',
  'commit',
  'verdict',
  'evaluator',
  'at',
  'findings',
]);

function isPlainObject(value: unknown): value is Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    return false;
  }
  const prototype = Object.getPrototypeOf(value);
  return prototype === Object.prototype || prototype === null;
}

function isNonEmptyString(value: unknown): value is string {
  return typeof value === 'string' && value.length > 0;
}

function isPositiveInteger(value: unknown): value is number {
  return typeof value === 'number' && Number.isInteger(value) && value > 0;
}

function isEventType(value: unknown): value is JournalEvent['type'] {
  return (
    value === 'attempt_started' ||
    value === 'attempt_result' ||
    value === 'activity' ||
    value === 'decision'
  );
}

function isOutcome(value: unknown): value is AttemptResult['outcome'] {
  return value === 'reached' || value === 'blocked';
}

function isActivityKind(value: unknown): value is ActivityKind {
  return value === 'read' || value === 'write' || value === 'other';
}

function isDecisionKind(value: unknown): value is DecisionKind {
  return (
    value === 'accept' ||
    value === 'reject' ||
    value === 'defer' ||
    value === 'abandon'
  );
}

function isVerdict(value: unknown): value is Verdict {
  return value === 'pass' || value === 'fail' || value === 'unevaluated';
}

function collectUnknownKeys(
  record: Record<string, unknown>,
  allowedKeys: ReadonlySet<string>,
  problems: string[],
): void {
  for (const key of Object.keys(record)) {
    if (!allowedKeys.has(key)) {
      problems.push(`Unknown key ${key}.`);
    }
  }
}

export function isTimestamp(value: unknown): value is string {
  return (
    typeof value === 'string' &&
    TIMESTAMP_PATTERN.test(value) &&
    !Number.isNaN(Date.parse(value))
  );
}

export function parseEvent(
  value: unknown,
): { ok: true; event: JournalEvent } | { ok: false; problems: string[] } {
  if (!isPlainObject(value)) {
    return { ok: false, problems: ['Event must be a plain object.'] };
  }

  const problems: string[] = [];

  if (!Object.hasOwn(value, 'v')) {
    problems.push('v is required.');
  } else if (value.v !== 1) {
    problems.push('v must be 1.');
  }

  const rawType = value.type;
  const eventType = isEventType(rawType) ? rawType : undefined;
  if (!Object.hasOwn(value, 'type')) {
    problems.push('type is required.');
  } else if (eventType === undefined) {
    problems.push(
      'type must be one of attempt_started, attempt_result, activity, decision.',
    );
  }

  const rawAt = value.at;
  const at = isTimestamp(rawAt) ? rawAt : undefined;
  if (!Object.hasOwn(value, 'at')) {
    problems.push('at is required.');
  } else if (at === undefined) {
    problems.push('at must be a valid UTC ISO 8601 timestamp.');
  }

  const rawNode = value.node;
  const node = isNonEmptyString(rawNode) ? rawNode : undefined;
  if (!Object.hasOwn(value, 'node')) {
    problems.push('node is required.');
  } else if (node === undefined) {
    problems.push('node must be a non-empty string.');
  }

  const hasAttempt = Object.hasOwn(value, 'attempt');
  const attempt =
    hasAttempt && isNonEmptyString(value.attempt) ? value.attempt : undefined;
  if (hasAttempt) {
    if (attempt === undefined) {
      problems.push('attempt must be a non-empty string.');
    }
  } else if (eventType !== undefined && eventType !== 'decision') {
    problems.push('attempt is required.');
  }

  // Without a valid type, neither type-specific keys nor the allowed key set is known.
  if (eventType === undefined) {
    return { ok: false, problems };
  }

  switch (eventType) {
    case 'attempt_started': {
      const executor = isNonEmptyString(value.executor)
        ? value.executor
        : undefined;
      if (!Object.hasOwn(value, 'executor')) {
        problems.push('executor is required.');
      } else if (executor === undefined) {
        problems.push('executor must be a non-empty string.');
      }

      const hasBaseCommit = Object.hasOwn(value, 'base_commit');
      const baseCommit =
        hasBaseCommit && isNonEmptyString(value.base_commit)
          ? value.base_commit
          : undefined;
      if (hasBaseCommit && baseCommit === undefined) {
        problems.push('base_commit must be a non-empty string.');
      }

      collectUnknownKeys(value, ATTEMPT_STARTED_KEYS, problems);

      if (
        problems.length > 0 ||
        at === undefined ||
        node === undefined ||
        attempt === undefined ||
        executor === undefined
      ) {
        return { ok: false, problems };
      }

      const event: AttemptStarted = {
        v: 1,
        type: 'attempt_started',
        at,
        node,
        attempt,
        executor,
      };
      if (baseCommit !== undefined) {
        event.base_commit = baseCommit;
      }
      return { ok: true, event };
    }

    case 'attempt_result': {
      const outcome = isOutcome(value.outcome) ? value.outcome : undefined;
      if (!Object.hasOwn(value, 'outcome')) {
        problems.push('outcome is required.');
      } else if (outcome === undefined) {
        problems.push('outcome must be reached or blocked.');
      }

      const hasCommit = Object.hasOwn(value, 'commit');
      const commit =
        hasCommit && isNonEmptyString(value.commit) ? value.commit : undefined;
      if (hasCommit) {
        if (commit === undefined) {
          problems.push('commit must be a non-empty string.');
        }
      } else if (outcome === 'reached') {
        problems.push('commit is required when outcome is reached.');
      }

      const hasDetail = Object.hasOwn(value, 'detail');
      const detail =
        hasDetail && typeof value.detail === 'string'
          ? value.detail
          : undefined;
      if (hasDetail && detail === undefined) {
        problems.push('detail must be a string.');
      }

      collectUnknownKeys(value, ATTEMPT_RESULT_KEYS, problems);

      if (
        problems.length > 0 ||
        at === undefined ||
        node === undefined ||
        attempt === undefined ||
        outcome === undefined
      ) {
        return { ok: false, problems };
      }

      const event: AttemptResult = {
        v: 1,
        type: 'attempt_result',
        at,
        node,
        attempt,
        outcome,
      };
      if (commit !== undefined) {
        event.commit = commit;
      }
      if (detail !== undefined) {
        event.detail = detail;
      }
      return { ok: true, event };
    }

    case 'activity': {
      const kind = isActivityKind(value.kind) ? value.kind : undefined;
      if (!Object.hasOwn(value, 'kind')) {
        problems.push('kind is required.');
      } else if (kind === undefined) {
        problems.push('kind must be one of read, write, other.');
      }

      const hasPid = Object.hasOwn(value, 'pid');
      const pid =
        hasPid && isPositiveInteger(value.pid) ? value.pid : undefined;
      if (hasPid && pid === undefined) {
        problems.push('pid must be a positive integer.');
      }

      const hasDetail = Object.hasOwn(value, 'detail');
      const detail =
        hasDetail && typeof value.detail === 'string'
          ? value.detail
          : undefined;
      if (hasDetail && detail === undefined) {
        problems.push('detail must be a string.');
      }

      collectUnknownKeys(value, ACTIVITY_KEYS, problems);

      if (
        problems.length > 0 ||
        at === undefined ||
        node === undefined ||
        attempt === undefined ||
        kind === undefined
      ) {
        return { ok: false, problems };
      }

      const event: Activity = {
        v: 1,
        type: 'activity',
        at,
        node,
        attempt,
        kind,
      };
      if (pid !== undefined) {
        event.pid = pid;
      }
      if (detail !== undefined) {
        event.detail = detail;
      }
      return { ok: true, event };
    }

    case 'decision': {
      const decision = isDecisionKind(value.decision)
        ? value.decision
        : undefined;
      if (!Object.hasOwn(value, 'decision')) {
        problems.push('decision is required.');
      } else if (decision === undefined) {
        problems.push('decision must be one of accept, reject, defer, abandon.');
      }

      const by = isNonEmptyString(value.by) ? value.by : undefined;
      if (!Object.hasOwn(value, 'by')) {
        problems.push('by is required.');
      } else if (by === undefined) {
        problems.push('by must be a non-empty string.');
      }

      const hasNote = Object.hasOwn(value, 'note');
      const note =
        hasNote && typeof value.note === 'string' ? value.note : undefined;
      if (hasNote && note === undefined) {
        problems.push('note must be a string.');
      }

      collectUnknownKeys(value, DECISION_KEYS, problems);

      if (
        problems.length > 0 ||
        at === undefined ||
        node === undefined ||
        decision === undefined ||
        by === undefined
      ) {
        return { ok: false, problems };
      }

      const event: Decision =
        attempt !== undefined
          ? { v: 1, type: 'decision', at, node, attempt, decision, by }
          : { v: 1, type: 'decision', at, node, decision, by };
      if (note !== undefined) {
        event.note = note;
      }
      return { ok: true, event };
    }
  }
}

export function parseReceipt(
  value: unknown,
  file: string,
): { ok: true; receipt: Receipt } | { ok: false; problems: string[] } {
  if (!isPlainObject(value)) {
    return { ok: false, problems: ['Receipt must be a plain object.'] };
  }

  const problems: string[] = [];

  if (!Object.hasOwn(value, 'v')) {
    problems.push('v is required.');
  } else if (value.v !== 1) {
    problems.push('v must be 1.');
  }

  const node = isNonEmptyString(value.node) ? value.node : undefined;
  if (!Object.hasOwn(value, 'node')) {
    problems.push('node is required.');
  } else if (node === undefined) {
    problems.push('node must be a non-empty string.');
  }

  const attempt = isNonEmptyString(value.attempt) ? value.attempt : undefined;
  if (!Object.hasOwn(value, 'attempt')) {
    problems.push('attempt is required.');
  } else if (attempt === undefined) {
    problems.push('attempt must be a non-empty string.');
  }

  const commit = isNonEmptyString(value.commit) ? value.commit : undefined;
  if (!Object.hasOwn(value, 'commit')) {
    problems.push('commit is required.');
  } else if (commit === undefined) {
    problems.push('commit must be a non-empty string.');
  }

  const verdict = isVerdict(value.verdict) ? value.verdict : undefined;
  if (!Object.hasOwn(value, 'verdict')) {
    problems.push('verdict is required.');
  } else if (verdict === undefined) {
    problems.push('verdict must be one of pass, fail, unevaluated.');
  }

  const evaluator = isNonEmptyString(value.evaluator)
    ? value.evaluator
    : undefined;
  if (!Object.hasOwn(value, 'evaluator')) {
    problems.push('evaluator is required.');
  } else if (evaluator === undefined) {
    problems.push('evaluator must be a non-empty string.');
  }

  const at = isTimestamp(value.at) ? value.at : undefined;
  if (!Object.hasOwn(value, 'at')) {
    problems.push('at is required.');
  } else if (at === undefined) {
    problems.push('at must be a valid UTC ISO 8601 timestamp.');
  }

  const findings: ReceiptFinding[] = [];
  const rawFindings = value.findings;
  const hasFindingsArray = Array.isArray(rawFindings);
  if (!Object.hasOwn(value, 'findings')) {
    problems.push('findings is required.');
  } else if (!hasFindingsArray) {
    problems.push('findings must be an array.');
  } else {
    for (const [index, item] of rawFindings.entries()) {
      if (!isPlainObject(item)) {
        problems.push(`findings[${index}] must be a plain object.`);
        continue;
      }

      const detail = typeof item.detail === 'string' ? item.detail : undefined;
      if (!Object.hasOwn(item, 'detail')) {
        problems.push(`findings[${index}].detail is required.`);
      } else if (detail === undefined) {
        problems.push(`findings[${index}].detail must be a string.`);
      }

      const hasCriterion = Object.hasOwn(item, 'criterion');
      const criterion =
        hasCriterion && isNonEmptyString(item.criterion)
          ? item.criterion
          : undefined;
      if (hasCriterion && criterion === undefined) {
        problems.push(
          `findings[${index}].criterion must be a non-empty string.`,
        );
      }

      for (const key of Object.keys(item)) {
        if (key !== 'detail' && key !== 'criterion') {
          problems.push(`Unknown key findings[${index}].${key}.`);
        }
      }

      if (detail !== undefined && (!hasCriterion || criterion !== undefined)) {
        const finding: ReceiptFinding =
          criterion !== undefined ? { criterion, detail } : { detail };
        findings.push(finding);
      }
    }
  }

  collectUnknownKeys(value, RECEIPT_KEYS, problems);

  if (
    problems.length > 0 ||
    node === undefined ||
    attempt === undefined ||
    commit === undefined ||
    verdict === undefined ||
    evaluator === undefined ||
    at === undefined ||
    !hasFindingsArray
  ) {
    return { ok: false, problems };
  }

  return {
    ok: true,
    receipt: {
      v: 1,
      node,
      attempt,
      commit,
      verdict,
      evaluator,
      at,
      findings,
      file,
    },
  };
}

export function serializeEvent(event: JournalEvent): string {
  const ordered: Record<string, unknown> = {
    v: event.v,
    type: event.type,
    at: event.at,
    node: event.node,
  };

  if (event.attempt !== undefined) {
    ordered.attempt = event.attempt;
  }

  switch (event.type) {
    case 'attempt_started': {
      ordered.executor = event.executor;
      if (event.base_commit !== undefined) {
        ordered.base_commit = event.base_commit;
      }
      break;
    }
    case 'attempt_result': {
      ordered.outcome = event.outcome;
      if (event.commit !== undefined) {
        ordered.commit = event.commit;
      }
      if (event.detail !== undefined) {
        ordered.detail = event.detail;
      }
      break;
    }
    case 'activity': {
      ordered.kind = event.kind;
      if (event.pid !== undefined) {
        ordered.pid = event.pid;
      }
      if (event.detail !== undefined) {
        ordered.detail = event.detail;
      }
      break;
    }
    case 'decision': {
      ordered.decision = event.decision;
      ordered.by = event.by;
      if (event.note !== undefined) {
        ordered.note = event.note;
      }
      break;
    }
  }

  return JSON.stringify(ordered);
}
```