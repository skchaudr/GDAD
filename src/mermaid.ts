// The graph as Markdown with a Mermaid diagram: a derived view, rewritten from nodes/ and the records.
import type { State } from './types.ts';
import { findingsBlock, renderDetail, type ViewInput } from './view.ts';

const STATE_STYLE: Record<State, string> = {
  not_started: 'fill:#ffffff,stroke:#888888',
  running: 'fill:#dbeafe,stroke:#2563eb',
  blocked: 'fill:#fee2e2,stroke:#dc2626',
  awaiting_evaluation: 'fill:#fef9c3,stroke:#ca8a04',
  unmatched_receipt: 'fill:#ffedd5,stroke:#ea580c',
  evaluated_pass: 'fill:#dcfce7,stroke:#16a34a',
  evaluated_fail: 'fill:#fee2e2,stroke:#dc2626',
  unevaluated: 'fill:#ffedd5,stroke:#ea580c',
  accepted: 'fill:#16a34a,stroke:#14532d,color:#ffffff',
  rejected: 'fill:#dc2626,stroke:#7f1d1d,color:#ffffff',
  deferred: 'fill:#e5e7eb,stroke:#6b7280,stroke-dasharray:4 3',
  abandoned: 'fill:#9ca3af,stroke:#374151,stroke-dasharray:4 3',
};

/** Mermaid label text: quotes and markup characters become entities. */
function label(text: string): string {
  return text.replace(/&/g, '#amp;').replace(/"/g, '#quot;').replace(/</g, '#lt;').replace(/>/g, '#gt;');
}

export function renderMermaid(input: ViewInput): string[] {
  const ids = [...input.graph.nodes.keys()];
  const key = new Map(ids.map((id, i) => [id, `n${i}`]));
  const lines = ['flowchart TD'];
  const used = new Set<State>();

  for (const id of ids) {
    const node = input.graph.nodes.get(id)!;
    const state = input.statuses.get(id)!.state;
    used.add(state);
    const marks: string[] = [state];
    if (input.eligible.includes(id)) marks.push('eligible');
    if (node.malformed) marks.push('malformed');
    const title = node.title.length > 0 ? node.title : '(no title)';
    lines.push(`  ${key.get(id)}["<b>${label(id)}</b><br/>${label(title)}<br/><i>${marks.join(' · ')}</i>"]`);
  }
  // An edge runs from a dependency to the node that depends on it; missing ids are findings, not nodes.
  for (const id of ids) {
    for (const dep of new Set(input.graph.nodes.get(id)!.depends_on)) {
      if (dep !== id && key.has(dep)) lines.push(`  ${key.get(dep)} --> ${key.get(id)}`);
    }
  }
  for (const state of [...used].sort()) {
    lines.push(`  classDef ${state} ${STATE_STYLE[state]}`);
    const members = ids.filter((id) => input.statuses.get(id)!.state === state).map((id) => key.get(id));
    lines.push(`  class ${members.join(',')} ${state}`);
  }
  const eligible = ids.filter((id) => input.eligible.includes(id)).map((id) => key.get(id));
  if (eligible.length > 0) {
    lines.push('  classDef eligible stroke-width:4px');
    lines.push(`  class ${eligible.join(',')} eligible`);
  }
  return lines;
}

export function renderMarkdown(input: ViewInput): string {
  const out = [
    '# GDAD graph',
    '',
    `Derived from nodes/ and .gdad/ at ${input.now.toISOString()}. Do not edit; edit the node files.`,
    '',
    `Eligible now: ${input.eligible.length > 0 ? input.eligible.join(', ') : '(none)'}`,
    '',
    '```mermaid',
    ...renderMermaid(input),
    '```',
    '',
  ];
  if (input.findings.length > 0) {
    out.push('## Findings', '', '```text', ...findingsBlock(input.findings), '```', '');
  }
  for (const id of input.graph.nodes.keys()) {
    out.push(`## ${id}`, '', '```text', ...renderDetail(id, input), '```', '');
  }
  return out.join('\n');
}
