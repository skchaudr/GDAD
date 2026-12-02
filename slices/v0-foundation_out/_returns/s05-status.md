=== FILE: src/status.ts ===
```ts
import type {
  Activity,
  AttemptResult,
  Decision,
  DecisionKind,
  Finding,
  JournalEvent,
  NodeStatus,
  Receipt,
  State,
  Timestamp,
  Verdict,
} from './types.ts';

type NodeTracker = {
  registeredAttempts: Set<string>;
  latestAttempt: string | undefined;
  executor: string | undefined;
  result: AttemptResult | undefined;
  receipt: Receipt | undefined;
  receiptTime: number;
  decision: Decision | undefined;
  lastActivity: Activity | undefined;
  lastEventAt: Timestamp | undefined;
};

const DECISION_STATES: Record<DecisionKind, State> = {
  accept: 'accepted',
  reject: 'rejected',
  defer: 'deferred',
  abandon: 'abandoned',
};

const VERDICT_STATES: Record<Verdict, State> = {
  pass: 'evaluated_pass',
  fail: 'evaluated_fail',
  unevaluated: 'unevaluated',
};

function deriveState(tracker: NodeTracker): State {
  if (tracker.latestAttempt === undefined) {
    return tracker.decision !== undefined ? DECISION_STATES[tracker.decision.decision] : 'not_started';
  }
  if (tracker.decision !== undefined) {
    return DECISION_STATES[tracker.decision.decision];
  }
  if (tracker.result === undefined) {
    return 'running';
  }
  if (tracker.result.outcome === 'blocked') {
    return 'blocked';
  }
  if (tracker.receipt === undefined) {
    return 'awaiting_evaluation';
  }
  if (tracker.receipt.commit !== tracker.result.commit) {
    return 'unmatched_receipt';
  }
  return VERDICT_STATES[tracker.receipt.verdict];
}

export function derive(
  nodeIds: readonly string[],
  events: readonly JournalEvent[],
  receipts: readonly Receipt[],
): { statuses: Map<string, NodeStatus>; findings: Finding[] } {
  const sortedNodeIds = [...new Set(nodeIds)].sort();
  const trackers = new Map<string, NodeTracker>();
  for (const id of sortedNodeIds) {
    trackers.set(id, {
      registeredAttempts: new Set<string>(),
      latestAttempt: undefined,
      executor: undefined,
      result: undefined,
      receipt: undefined,
      receiptTime: Number.NEGATIVE_INFINITY,
      decision: undefined,
      lastActivity: undefined,
      lastEventAt: undefined,
    });
  }

  const findings: Finding[] = [];

  for (const event of events) {
    const tracker = trackers.get(event.node);
    if (tracker === undefined) {
      const attemptPart = event.attempt !== undefined ? ` (attempt ${event.attempt})` : '';
      findings.push({
        kind: 'unknown_node',
        nodes: [event.node],
        detail: `${event.type} for unknown node ${event.node}${attemptPart}`,
      });
      continue;
    }

    switch (event.type) {
      case 'attempt_started': {
        if (tracker.registeredAttempts.has(event.attempt)) {
          findings.push({
            kind: 'bad_record',
            nodes: [event.node],
            detail: `attempt ${event.attempt} of ${event.node} started twice`,
          });
          break;
        }
        tracker.registeredAttempts.add(event.attempt);
        tracker.latestAttempt = event.attempt;
        tracker.executor = event.executor;
        // A new attempt supersedes prior attempt state and ends earlier decisions.
        tracker.result = undefined;
        tracker.lastActivity = undefined;
        tracker.decision = undefined;
        tracker.lastEventAt = event.at;
        break;
      }
      case 'attempt_result': {
        if (!tracker.registeredAttempts.has(event.attempt)) {
          findings.push({
            kind: 'orphan_record',
            nodes: [event.node],
            detail: `attempt_result for unregistered attempt ${event.attempt} of ${event.node}`,
          });
          break;
        }
        if (event.attempt === tracker.latestAttempt) {
          tracker.result = event;
          tracker.lastEventAt = event.at;
        }
        break;
      }
      case 'activity': {
        if (!tracker.registeredAttempts.has(event.attempt)) {
          findings.push({
            kind: 'orphan_record',
            nodes: [event.node],
            detail: `activity for unregistered attempt ${event.attempt} of ${event.node}`,
          });
          break;
        }
        if (event.attempt === tracker.latestAttempt) {
          tracker.lastActivity = event;
          tracker.lastEventAt = event.at;
        }
        break;
      }
      case 'decision': {
        if (event.attempt !== undefined) {
          if (!tracker.registeredAttempts.has(event.attempt)) {
            findings.push({
              kind: 'orphan_record',
              nodes: [event.node],
              detail: `decision for unregistered attempt ${event.attempt} of ${event.node}`,
            });
            break;
          }
          if (event.attempt === tracker.latestAttempt) {
            tracker.decision = event;
            tracker.lastEventAt = event.at;
          }
        } else {
          // Node-level decision applies before any attempt or after the latest attempt_started.
          tracker.decision = event;
        }
        break;
      }
    }
  }

  for (const receipt of receipts) {
    const tracker = trackers.get(receipt.node);
    if (tracker === undefined) {
      findings.push({
        kind: 'unknown_node',
        nodes: [receipt.node],
        file: receipt.file,
        detail: `receipt for unknown node ${receipt.node} (attempt ${receipt.attempt})`,
      });
      continue;
    }

    if (!tracker.registeredAttempts.has(receipt.attempt)) {
      findings.push({
        kind: 'orphan_record',
        nodes: [receipt.node],
        file: receipt.file,
        detail: `receipt for unregistered attempt ${receipt.attempt} of ${receipt.node}`,
      });
      continue;
    }

    if (receipt.attempt !== tracker.latestAttempt) {
      continue;
    }

    const parsedAt = Date.parse(receipt.at);
    if (
      tracker.receipt === undefined ||
      parsedAt >= tracker.receiptTime ||
      Number.isNaN(tracker.receiptTime)
    ) {
      tracker.receipt = receipt;
      tracker.receiptTime = parsedAt;
    }
  }

  const statuses = new Map<string, NodeStatus>();
  for (const id of sortedNodeIds) {
    const tracker = trackers.get(id)!;
    const state = deriveState(tracker);
    const status: NodeStatus = {
      id,
      state,
      attempts: tracker.registeredAttempts.size,
      provisional: state !== 'accepted',
    };
    if (tracker.latestAttempt !== undefined) {
      status.attempt = tracker.latestAttempt;
    }
    if (tracker.executor !== undefined) {
      status.executor = tracker.executor;
    }
    if (tracker.result !== undefined) {
      status.result = tracker.result;
    }
    if (tracker.receipt !== undefined) {
      status.receipt = tracker.receipt;
    }
    if (tracker.decision !== undefined) {
      status.decision = tracker.decision;
    }
    if (tracker.lastActivity !== undefined) {
      status.lastActivity = tracker.lastActivity;
    }
    if (tracker.lastEventAt !== undefined) {
      status.lastEventAt = tracker.lastEventAt;
    }
    statuses.set(id, status);
  }

  return { statuses, findings };
}

export function releases(status: NodeStatus): boolean {
  return status.state === 'accepted' || status.state === 'evaluated_pass';
}
```