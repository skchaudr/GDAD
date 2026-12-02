=== FILE: src/view.ts ===
```ts
import { formatAge } from './activity.ts';
import type { ActivityState, Finding, Graph, NodeStatus } from './types.ts';

export type ViewInput = {
  graph: Graph;
  statuses: ReadonlyMap<string, NodeStatus>;
  eligible: string[];
  activity: ReadonlyMap<string, ActivityState>;
  findings: Finding[];
  now: Date;
};

function formatTitle(title: string): string {
  return title.length > 0 ? title : '(no title)';
}

function formatList(items: readonly string[]): string {
  return items.length > 0 ? items.join(', ') : '(none)';
}

function uniqueDependencies(dependsOn: readonly string[]): string[] {
  const seen = new Set<string>();
  const unique: string[] = [];
  for (const dependency of dependsOn) {
    if (!seen.has(dependency)) {
      seen.add(dependency);
      unique.push(dependency);
    }
  }
  return unique;
}

function formatStatusAge(status: NodeStatus, now: Date): string {
  if (status.lastEventAt === undefined) {
    return 'unknown';
  }
  return formatAge(now.getTime() - Date.parse(status.lastEventAt));
}

export function findingLine(f: Finding): string {
  const base = `  ! ${f.kind} [${f.nodes.join(', ')}] ${f.detail}`;
  if (!f.file) {
    return base;
  }
  if (f.line !== undefined) {
    return `${base} (${f.file}:${f.line})`;
  }
  return `${base} (${f.file})`;
}

export function findingsBlock(findings: Finding[]): string[] {
  return [`Findings: ${findings.length}`, ...findings.map(findingLine)];
}

export function renderSummary(input: ViewInput): string[] {
  const lines: string[] = [];
  const nodeIds = [...input.graph.nodes.keys()].sort();

  lines.push(`Nodes: ${nodeIds.length}`);
  for (const id of nodeIds) {
    const node = input.graph.nodes.get(id);
    if (node === undefined) {
      continue;
    }
    const status = input.statuses.get(id);
    const state = status !== undefined ? status.state : 'not_started';
    const deps = uniqueDependencies(node.depends_on);

    const parts = [`  ${id}`, state, formatTitle(node.title)];
    if (deps.length > 0) {
      parts.push(`[depends on: ${deps.join(', ')}]`);
    }
    if (node.malformed) {
      parts.push('(malformed)');
    }
    lines.push(parts.join('  '));
  }

  lines.push('Depth:');
  if (input.graph.layers.length === 0) {
    lines.push('  (none)');
  } else {
    for (const [index, layer] of input.graph.layers.entries()) {
      lines.push(`  ${index + 1}: ${formatList(layer)}`);
    }
  }

  if (input.graph.unordered.length > 0) {
    lines.push(`Unordered: ${input.graph.unordered.join(', ')}`);
  }

  lines.push(`Eligible now: ${formatList(input.eligible)}`);

  if (input.activity.size > 0) {
    lines.push('Active:');
    const activeIds = [...input.activity.keys()].sort();
    for (const id of activeIds) {
      const activityState = input.activity.get(id);
      if (activityState === undefined) {
        continue;
      }
      const status = input.statuses.get(id);
      const attempt = status?.attempt ?? '(none)';
      const executor = status?.executor ?? '(unknown)';
      const age = status !== undefined ? formatStatusAge(status, input.now) : 'unknown';
      lines.push(`  ${id}  ${attempt}  ${executor}  ${activityState}  last event ${age} ago`);
    }
  }

  lines.push(...findingsBlock(input.findings));
  return lines;
}

export function renderDetail(id: string, input: ViewInput): string[] {
  const node = input.graph.nodes.get(id);
  if (node === undefined) {
    throw new Error(`Unknown node id: ${id}`);
  }
  const status = input.statuses.get(id);
  if (status === undefined) {
    throw new Error(`Missing status for node id: ${id}`);
  }

  const lines: string[] = [];
  const deps = uniqueDependencies(node.depends_on);
  const dependents = input.graph.dependents.get(id) ?? [];

  lines.push(`${node.id}: ${formatTitle(node.title)}`);
  if (node.why) {
    lines.push(`Why: ${node.why}`);
  }
  lines.push(`Scope: ${node.scope}`);
  lines.push(`Depends on: ${formatList(deps)}`);
  lines.push(`Depended on by: ${formatList(dependents)}`);
  if (node.malformed) {
    lines.push('Malformed: yes');
  }
  lines.push(`Status: ${status.state}`);
  lines.push(`Provisional: ${status.provisional ? 'yes' : 'no'}`);
  lines.push(`Eligible now: ${input.eligible.includes(id) ? 'yes' : 'no'}`);

  if (status.attempt !== undefined) {
    const executor = status.executor ?? '(unknown)';
    lines.push(`Attempt: ${status.attempt} (${status.attempts} total), executor ${executor}`);

    if (status.result !== undefined) {
      const resultParts = [`Result: ${status.result.outcome}`];
      if (status.result.commit) {
        resultParts.push(` ${status.result.commit}`);
      }
      if (status.result.detail) {
        resultParts.push(`: ${status.result.detail}`);
      }
      lines.push(resultParts.join(''));
    }

    if (status.receipt !== undefined) {
      const receipt = status.receipt;
      lines.push(`Receipt: ${receipt.verdict} by ${receipt.evaluator} on ${receipt.commit} at ${receipt.at}`);
      for (const receiptFinding of receipt.findings) {
        if (receiptFinding.criterion) {
          lines.push(`  - [${receiptFinding.criterion}] ${receiptFinding.detail}`);
        } else {
          lines.push(`  - ${receiptFinding.detail}`);
        }
      }
    }

    const activityState = input.activity.get(id);
    if (activityState !== undefined) {
      lines.push(`Activity: ${activityState}, last event ${formatStatusAge(status, input.now)} ago`);
    }

    if (status.lastActivity !== undefined) {
      const lastActivity = status.lastActivity;
      const suffix = lastActivity.detail ? `: ${lastActivity.detail}` : '';
      lines.push(`Last activity: ${lastActivity.kind} at ${lastActivity.at}${suffix}`);
    }
  }

  if (status.decision !== undefined) {
    const decision = status.decision;
    lines.push(`Decision: ${decision.decision} by ${decision.by} at ${decision.at}`);
    if (decision.note) {
      lines.push(`  Note: ${decision.note}`);
    }
  }

  lines.push('Acceptance criteria:');
  if (node.acceptance_criteria.length === 0) {
    lines.push('  (none)');
  } else {
    for (const criterion of node.acceptance_criteria) {
      lines.push(`  ${criterion.id}  ${criterion.criterion}`);
    }
  }

  lines.push('Milestones:');
  if (node.milestones.length === 0) {
    lines.push('  (none)');
  } else {
    for (const milestone of node.milestones) {
      lines.push(`  - ${milestone}`);
    }
  }

  const nodeFindings = input.findings.filter((finding) => finding.nodes.includes(id));
  lines.push(...findingsBlock(nodeFindings));

  return lines;
}
```