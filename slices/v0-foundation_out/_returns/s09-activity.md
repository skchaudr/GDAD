=== FILE: src/activity.ts ===
```ts
import type { ActivityState, NodeStatus } from './types.ts';

export const STUCK_AFTER_MS = 90_000;

const SECOND_MS = 1_000;
const MINUTE_MS = 60 * SECOND_MS;
const HOUR_MS = 60 * MINUTE_MS;
const DAY_MS = 24 * HOUR_MS;
const TWO_DAYS_MS = 48 * HOUR_MS;

export function activityState(
  status: NodeStatus,
  now: Date,
  isAlive: (pid: number) => boolean,
): ActivityState | null {
  if (status.state !== 'running') {
    return null;
  }

  const pid = status.lastActivity?.pid;
  if (pid !== undefined && !isAlive(pid)) {
    return 'dead';
  }

  const ageMs =
    status.lastEventAt === undefined ? 0 : now.getTime() - Date.parse(status.lastEventAt);
  if (ageMs > STUCK_AFTER_MS) {
    return 'stuck';
  }

  if (status.lastActivity?.kind === 'write') {
    return 'writing';
  }

  return 'thinking';
}

export function pidAlive(pid: number): boolean {
  try {
    process.kill(pid, 0);
    return true;
  } catch (error: unknown) {
    if (typeof error === 'object' && error !== null && 'code' in error) {
      if (error.code === 'EPERM') {
        // The process exists, but this user lacks permission to signal it.
        return true;
      }
      if (error.code === 'ESRCH') {
        return false;
      }
    }
    throw error;
  }
}

export function formatAge(ms: number): string {
  const clampedMs = ms <= 0 ? 0 : ms;

  if (clampedMs < MINUTE_MS) {
    return `${Math.floor(clampedMs / SECOND_MS)}s`;
  }
  if (clampedMs < HOUR_MS) {
    return `${Math.floor(clampedMs / MINUTE_MS)}m`;
  }
  if (clampedMs < TWO_DAYS_MS) {
    return `${Math.floor(clampedMs / HOUR_MS)}h`;
  }
  return `${Math.floor(clampedMs / DAY_MS)}d`;
}
```